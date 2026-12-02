// This file is public domain, it can be freely copied without restrictions.
// SPDX-License-Identifier: CC0-1.0

// Hardware translation of the software dda()/drawWall() raycasting step.
// Fixed point format is Q16.16 (FRACTION_BITS = 16), matching fixed_math.h.
//
// worldMap[][] is modeled as an external synchronous memory: this module
// drives worldMap_rd_x/worldMap_rd_y as the read address and samples
// worldMap_rd_data one cycle later (classic single-port BRAM timing).
//
// drawWall() is not performed here - its arguments are produced as
// registered outputs, strobed by `done`, for a downstream drawing module.
`include "fixed.sv"
`include "seq_alu.sv"

module tt_um_franktype_dda #(
  parameter H_DISPLAY = 640, // DO NOT CHANGE THESE. These will be synthesized in hw
  parameter V_DISPLAY = 480 //  if you changed these then you must not be using the tiny tapeout
)(
  input  logic clk,
  input  logic rst_n,
  input  logic ena,
  input  logic unsigned[7:0] ui_in,
  output logic unsigned[7:0] uo_out,
  input  logic unsigned[7:0] uio_in,
  output logic unsigned[7:0] uio_out,
  output logic unsigned[7:0] uio_oe
);
  // old i/o port logic
  //input logic signed[31:0]  col,
  //input logic signed[31:0]  posX_f,
  //input logic signed[31:0]  posY_f,
  ////output  logic signed [31:0]  pixels, // 32bit memory H_DISPLAY*V_DISPLAY
  //output logic drawing_done,
  //output logic ready, // one-cycle pulse: the column just finished, safe to advance col
  //output logic unsigned[9:0] xAddr,
  //output logic unsigned[9:0] yAddr,
  //output logic unsigned[5:0] rgb

  //timeunit 1ns;
  //timeprecision 1ns;
  localparam int FRACTION_BITS = 8;
  localparam logic signed[15:0] FRACTION_DIVISOR = 16'h0100;
  localparam logic signed[15:0] planeZ_f = (1 << FRACTION_BITS) / 2;
  //fixed_point_t planeX = INT2FIXED(0), planeY = (2 << FRACTION_BITS)/3, planeZ = (1 << FRACTION_BITS) / 2;
  localparam logic signed[15:0] planeX_f = 0;
  localparam logic signed[15:0] planeY_f = (2 << FRACTION_BITS) / 3;
  //fixed_point_t dirX = INT2FIXED(-1), dirY = INT2FIXED(0); //initial direction vector
  // dirX_f/dirY_f are unit direction components, always in [-1.0, 1.0] in
  // this Q8.8 format - +-256 needs 10 signed bits (9 isn't enough: +256
  // doesn't fit in signed 9-bit range), not the full 16-bit word.
  logic signed[9:0] dirX_f;
  logic signed[9:0] dirY_f;

  // fixed uio pin roles - each pin always has the same direction, no
  // dynamic direction switching, so there's no bus-contention risk.
  localparam int UIO_POS_LOAD     = 1; // in
  localparam int UIO_MAP_REQ      = 2; // out
  localparam int UIO_RESULT_VALID = 3; // out

  assign uio_oe  = 8'b0000_1100; // bits 2,3 driven by us; rest are inputs

  logic pos_load;
  assign pos_load = uio_in[UIO_POS_LOAD];

  // player state, loaded serially via pos_load
  logic signed[15:0] posX_f, posY_f;
  logic unsigned[2:0] load_cnt; // counts 0..7, one pos_load byte per step

  // column counter - there are H_DISPLAY horizontal rays, one per column,
  // so this just free-runs 0..H_DISPLAY-1 and wraps, instead of taking col
  // from ui_in. H_DISPLAY=640 needs 10 bits, never negative.
  logic unsigned[9:0] col;

  // cameraX = fixed_mul(2*FRACTION_DIVISOR, fixed_div(INT2FIXED(col), INT2FIXED(H_DISPLAY))) - FRACTION_DIVISOR;
  logic signed[15:0] cameraX_f;
  logic unsigned[8:0] camera_acc; // ranges 0..256 (FRACTION_DIVISOR), needs 9 bits
  logic unsigned[2:0] camera_mod;
  logic signed[15:0] rayDirX_f;
  logic signed[15:0] rayDirY_f;

  assign cameraX_f = (16'(camera_acc) <<< 1) - FRACTION_DIVISOR;
  //assign cameraX_f = fixed_mul(
  //                      2 * FRACTION_DIVISOR,
  //                      fixed_div(col <<< FRACTION_BITS, 32'(H_DISPLAY) <<< FRACTION_BITS)
  //                    ) - FRACTION_DIVISOR;
  // This is correct but takes too much space for a division
  // Instead, we know we are going across our screen for 640 columns with
  // 2**16. From -1.0 to 1.0. So instead we we divide this and add 102.4
  // Adding 102 and 103 every 5

  assign rayDirX_f = dirX_f + fixed_mul(planeX_f, cameraX_f);
  assign rayDirY_f = dirY_f + fixed_mul(planeY_f, cameraX_f);

  // 9 bits signed: the fixed-point format only ever gives us 8 bits of
  // whole-number player/map position (Q8.8), +1 bit of headroom for the
  // +-1 edge-step arithmetic in SHOOT/RAY_INIT below.
  logic signed[8:0] mapX, mapY;
  logic signed[15:0] mapX_init, mapY_init;

  //fixed_point_t sideDistX;
  //fixed_point_t sideDistY;
  //fixed_point_t deltaDistX = (rayDirX == 0) ? 1e30 : fixed_abs(fixed_div(FRACTION_DIVISOR, rayDirX));
  //fixed_point_t deltaDistY = (rayDirY == 0) ? 1e30 : fixed_abs(fixed_div(FRACTION_DIVISOR, rayDirY));
  //fixed_point_t perpWallDist;
  logic signed[15:0] sideDistX_f, sideDistY_f;
  // deltaDistX_f/deltaDistY_f are now registers, latched from seq_div's
  // result once per column (see DIV_X_WAIT/DIV_Y_WAIT below) instead of
  // a continuous combinational divide.
  logic signed[15:0] deltaDistX_f, deltaDistY_f;

  // one shared sequential divide/multiply unit, time-multiplexed between
  // DIV_X/DIV_Y (divide) and RAY_INIT/RAY_INIT2 (multiply) - those pairs of
  // states never overlap, so one seq_alu instance covers all four instead
  // of a separate recip_div and seq_mul each paying for their own shift
  // registers. The numerator on the divide side is always FRACTION_DIVISOR,
  // never a variable, so seq_alu bakes that in instead of taking it as a
  // port.
  logic alu_op; // 0 = multiply, 1 = divide
  logic alu_start, alu_done;
  logic unsigned[8:0] alu_a;
  logic signed[15:0] alu_mul_b, alu_div_b, alu_result;
  logic alu_rst_n;
  assign alu_rst_n = rst_n && ena;
  // alu_op/alu_start/alu_a/alu_mul_b/alu_div_b assigns are below, right
  // after `state` is declared.

  seq_alu #(.WIDTH(16), .FRACTION_BITS(FRACTION_BITS), .A_BITS(9), .DIVISOR_BITS(9)) u_seq_alu (
    .clk(clk), .rst_n(alu_rst_n),
    .start(alu_start),
    .op(alu_op),
    .a(alu_a),
    .mul_b(alu_mul_b),
    .div_b(alu_div_b),
    .result(alu_result),
    .done(alu_done)
  );

  // what direction to step in x or y-direction - just the sign, since
  // the magnitude is always 1.
  logic stepX_neg, stepY_neg;

  assign stepX_neg = (rayDirX_f < 0);
  assign stepY_neg = (rayDirY_f < 0);

  logic side; //was a NS or a EW wall hit?
  // new thing we're using to keep track of ray walk state
  logic unsigned[3:0] tile_latched;

  // whether worldMap[mapX][mapY] was a wall tile, latched during CHECK_HIT

  assign mapX_init = cast_fix2int(posX_f);
  assign mapY_init = cast_fix2int(posY_f);

  // FSM mixed of logic input and a DDA Ray
  typedef enum logic[4:0] {
    IDLE, POS_LOAD,
    DIV_X, DIV_X_WAIT, DIV_Y, DIV_Y_WAIT,
    RAY_INIT, RAY_INIT_WAIT, RAY_INIT2, RAY_INIT2_WAIT, SHOOT,
    MAP_REQ_X, MAP_REQ_Y, CHECK_HIT,
    RESULT0, RESULT1, RESULT2
  } state_t;
  state_t state, next_state;

  assign alu_op    = (state == DIV_X) || (state == DIV_X_WAIT) || (state == DIV_Y) || (state == DIV_Y_WAIT);
  assign alu_start = (state == DIV_X) || (state == DIV_Y) || (state == RAY_INIT) || (state == RAY_INIT2);

  assign alu_div_b = (state == DIV_Y || state == DIV_Y_WAIT) ? rayDirY_f : rayDirX_f;

  logic signed[15:0] raySharedMul_a, raySharedMul_b;
  assign raySharedMul_a = (state == RAY_INIT || state == RAY_INIT_WAIT) ?
                            ((rayDirX_f < 0) ? posX_f - cast_int2fix(mapX_init)
                                              : cast_int2fix(mapX_init + 1) - posX_f) :
                            ((rayDirY_f < 0) ? posY_f - cast_int2fix(mapY_init)
                                              : cast_int2fix(mapY_init + 1) - posY_f);
  assign raySharedMul_b = (state == RAY_INIT || state == RAY_INIT_WAIT) ? deltaDistX_f : deltaDistY_f;
  assign alu_a     = raySharedMul_a[8:0];
  assign alu_mul_b = raySharedMul_b;

  logic map_req, result_valid;
  assign map_req      = (state == MAP_REQ_X) || (state == MAP_REQ_Y);
  assign result_valid = (state == RESULT0) || (state == RESULT1) || (state == RESULT2);
  // only [15:8]/[7:0] are ever sent (RESULT1/RESULT2), so there's no
  // reason to carry a 17th bit that's always discarded.
  logic signed[15:0] perpWallDist_f;
  assign perpWallDist_f = (side == 0) ? sideDistX_f - deltaDistX_f : sideDistY_f - deltaDistY_f;

  assign uio_out = { 4'b0, result_valid, map_req, 2'b0 };

  always_comb begin
    case (state)
      IDLE:      next_state = state_t'(pos_load ? POS_LOAD : DIV_X);
      POS_LOAD:  next_state = state_t'((load_cnt == 3'd7) ? IDLE : POS_LOAD);
      DIV_X:      next_state = DIV_X_WAIT;
      DIV_X_WAIT: next_state = state_t'(alu_done ? DIV_Y : DIV_X_WAIT);
      DIV_Y:      next_state = DIV_Y_WAIT;
      DIV_Y_WAIT: next_state = state_t'(alu_done ? RAY_INIT : DIV_Y_WAIT);
      RAY_INIT:       next_state = RAY_INIT_WAIT;
      RAY_INIT_WAIT:  next_state = state_t'(alu_done ? RAY_INIT2 : RAY_INIT_WAIT);
      RAY_INIT2:      next_state = RAY_INIT2_WAIT;
      RAY_INIT2_WAIT: next_state = state_t'(alu_done ? MAP_REQ_X : RAY_INIT2_WAIT);
      MAP_REQ_X: next_state = MAP_REQ_Y;
      MAP_REQ_Y: next_state = CHECK_HIT;
      CHECK_HIT: next_state = state_t'((ui_in[3:0] != 0) ? RESULT0 : SHOOT); // ui_in[3:0] is stored in tile_latch one cycle later
      SHOOT:     next_state = MAP_REQ_X;
      RESULT0:   next_state = RESULT1;
      RESULT1:   next_state = RESULT2;
      RESULT2:   next_state = state_t'((col == H_DISPLAY - 1) ? IDLE : DIV_X);
      default:   next_state = IDLE;
    endcase
  end

  logic unsigned[7:0] mapX_byte, mapY_byte;
  assign mapX_byte = mapX[7:0];
  assign mapY_byte = mapY[7:0];

  assign uo_out = (state == MAP_REQ_X) ? mapX_byte :
                  (state == MAP_REQ_Y) ? mapY_byte :
                  (state == RESULT0)   ? {3'b0, tile_latched, side} :
                  (state == RESULT1)   ? perpWallDist_f[15:8] :
                  (state == RESULT2)   ? perpWallDist_f[7:0] :
                  8'b0;

  // logic fsm logic
  // Output logic,
  always_ff @(posedge clk) begin
    if (~rst_n || ~ena) begin
      state        <= IDLE;
      load_cnt     <= 0;
      posX_f       <= 0;
      posY_f       <= 0;
      dirX_f       <= 0;
      dirY_f       <= 0;
      col          <= 0;
      mapX         <= 0;
      mapY         <= 0;
      sideDistX_f  <= 0;
      sideDistY_f  <= 0;
      deltaDistX_f <= 0;
      deltaDistY_f <= 0;
      side         <= 0;
      tile_latched <= 0;
      camera_acc   <= 0;
      camera_mod   <= 0;
    end else begin
      state <= next_state;
      case (state)
        IDLE: begin
          if (pos_load) begin
            load_cnt <= 0;
          end
        end
        POS_LOAD: begin
          load_cnt <= load_cnt + 3'd1;
          case (load_cnt)
            3'd0: posX_f[15:8]  <= ui_in;
            3'd1: posX_f[7:0]   <= ui_in;
            3'd2: posY_f[15:8]  <= ui_in;
            3'd3: posY_f[7:0]   <= ui_in;
            // still 2 incoming bytes each (unchanged host protocol), but
            // only the low 2 bits of the high byte are kept - the rest are
            // guaranteed sign-extension padding for any dirX_f/dirY_f
            // that's actually in range.
            3'd4: dirX_f[9:8]   <= ui_in[1:0];
            3'd5: dirX_f[7:0]   <= ui_in;
            3'd6: dirY_f[9:8]   <= ui_in[1:0];
            3'd7: dirY_f[7:0]   <= ui_in;
            default: ;
          endcase
        end
        DIV_X_WAIT: begin
          if (alu_done) deltaDistX_f <= fixed_abs(alu_result);
        end
        DIV_Y_WAIT: begin
          if (alu_done) deltaDistY_f <= fixed_abs(alu_result);
        end
        RAY_INIT: begin
          mapX <= 9'(mapX_init);
          mapY <= 9'(mapY_init);
          side <= 0;
        end
        RAY_INIT_WAIT: begin
          if (alu_done) sideDistX_f <= alu_result;
        end
        RAY_INIT2_WAIT: begin
          if (alu_done) sideDistY_f <= alu_result;
        end
        SHOOT: begin
          if (sideDistX_f < sideDistY_f) begin
            sideDistX_f <= sideDistX_f + deltaDistX_f;
            mapX <= stepX_neg ? mapX - 9'd1 : mapX + 9'd1;
            side <= 0;
          end else begin
            sideDistY_f <= sideDistY_f + deltaDistY_f;
            mapY <= stepY_neg ? mapY - 9'd1 : mapY + 9'd1;
            side <= 1;
          end
        end
        CHECK_HIT: begin
          tile_latched <= ui_in[3:0];
        end
        RESULT2: begin
          if (col == H_DISPLAY-1) begin
            col <= 0;
            camera_acc <= 0;
            camera_mod <= 0;
          end else begin
            col <= col + 1;
            camera_acc <= camera_acc + ((camera_mod == 2 || camera_mod == 4) ? 9'd1 : 9'd0);
            camera_mod <= (camera_mod == 3'd4) ? 0: camera_mod + 1;
          end
        end
        default: ; // DIV_X/Y, RAY_INIT2, MAP_REQ_X/Y, RESULT0-1 : nothing to register
      endcase
    end
  end

endmodule
