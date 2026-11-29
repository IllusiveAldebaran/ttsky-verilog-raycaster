// This file is public domain, it can be freely copied without restrictions.
// SPDX-License-Identifier: CC0-1.0

// TinyTapeout-side DDA raycasting core. Talks to an FPGA host over the
// standard ui_in/uo_out/uio_* pins. The FPGA owns the framebuffer, VGA
// timing, worldMap storage, and player movement; this chip just walks one
// ray per requested column and reports back (wall_hit, side, perpWallDist).
// Fixed point format is Q16.16 (FRACTION_BITS = 16), matching fixed_math.h.
//
// Protocol. Everything below assumes the FPGA drives this chip's `clk`
// directly - same clock domain end to end, so every transfer below is a
// fixed-cycle-count burst. No ack/valid handshake lines are needed because
// there's no metastability risk and no latency uncertainty to absorb.
//
//   pos_load (uio_in[1], FPGA->TT, held 9 cycles):
//     The first cycle is just this chip noticing the strobe (no data is
//     captured on it). Then ui_in streams, one byte per cycle:
//       posX_f[31:24], posX_f[23:16], posX_f[15:8], posX_f[7:0],
//       posY_f[31:24], posY_f[23:16], posY_f[15:8], posY_f[7:0]
//
//   col_req (uio_in[0], FPGA->TT, 1 cycle):
//     ui_in holds the column index (0-255) that same cycle. Starts a ray
//     walk. The FPGA must wait for the matching result_valid burst (below)
//     before issuing another col_req or pos_load - there's no queueing.
//     Specifically: wait one full cycle *after* result_valid drops before
//     asserting col_req/pos_load again. The transition edge into IDLE
//     still dispatches this chip's register updates on the pre-edge state,
//     so col_req/pos_load aren't actually honored until the cycle after
//     IDLE first becomes visible on this chip's own internal state - one
//     cycle later than "result_valid just went low."
//
//   map_req (uio_out[2], TT->FPGA, held 2 cycles):
//     uo_out holds mapX on the first cycle, mapY on the second (each
//     0-255, zero-extended). The FPGA's worldMap read must behave like a
//     plain synchronous ROM/BRAM: register whichever address byte is on
//     uo_out each cycle map_req is high, then present worldMap[mapX][mapY]
//     on ui_in exactly 1 cycle after map_req drops - no ack needed.
//
//   result_valid (uio_out[3], TT->FPGA, held 5 cycles):
//     uo_out streams, one byte per cycle:
//       {3'b0, wall_hit[3:0], side}, then
//       perpWallDist_f[31:24], [23:16], [15:8], [7:0]
`include "fixed.sv"

module tt_um_franktype_dda (
  input  logic clk,
  input  logic rst_n,
  input  logic ena,
  input  logic unsigned[7:0] ui_in,
  output logic unsigned[7:0] uo_out,
  input  logic unsigned[7:0] uio_in,
  output logic unsigned[7:0] uio_out,
  output logic unsigned[7:0] uio_oe
);

  localparam int FRACTION_BITS = 16;
  localparam logic signed[31:0] FRACTION_DIVISOR = 32'h00010000;
  localparam logic signed[31:0] planeZ_f = (1 << FRACTION_BITS) / 2;
  localparam logic signed[31:0] planeX_f = 0;
  localparam logic signed[31:0] planeY_f = (2 << FRACTION_BITS) / 3;
  localparam logic signed[31:0] dirX_f = {-16'sd1, 16'd0};
  localparam logic signed[31:0] dirY_f = 32'sd0;
  localparam int H_DISPLAY = 256; // column index capped to one byte

  // fixed uio pin roles - each pin always has the same direction, no
  // dynamic direction switching, so there's no bus-contention risk.
  localparam int UIO_COL_REQ      = 0; // in
  localparam int UIO_POS_LOAD     = 1; // in
  localparam int UIO_MAP_REQ      = 2; // out
  localparam int UIO_RESULT_VALID = 3; // out

  assign uio_oe  = 8'b0000_1100; // bits 2,3 driven by us; rest are inputs

  logic col_req, pos_load;
  assign col_req  = uio_in[UIO_COL_REQ];
  assign pos_load = uio_in[UIO_POS_LOAD];

  // player state, loaded serially via pos_load
  logic signed[31:0] posX_f, posY_f;
  logic signed[31:0] col_r;
  logic unsigned[3:0] load_cnt;

  // ray walk state
  logic signed[31:0] mapX, mapY;
  logic signed[31:0] sideDistX_f, sideDistY_f;
  logic side;
  logic unsigned[3:0] tile_latched;

  logic signed[31:0] cameraX_f, rayDirX_f, rayDirY_f;
  logic signed[31:0] deltaDistX_f, deltaDistY_f;
  logic signed[1:0] stepX, stepY;
  logic signed[31:0] mapX_init, mapY_init;
  logic signed[31:0] perpWallDist_now;

  assign cameraX_f = fixed_mul(
                        2 * FRACTION_DIVISOR,
                        fixed_div(col_r <<< FRACTION_BITS, 32'(H_DISPLAY) <<< FRACTION_BITS)
                      ) - FRACTION_DIVISOR;
  assign rayDirX_f = dirX_f + fixed_mul(planeX_f, cameraX_f);
  assign rayDirY_f = dirY_f + fixed_mul(planeY_f, cameraX_f);
  assign deltaDistX_f = (rayDirX_f == 0) ? 32'(1<<30) : fixed_abs(fixed_div(FRACTION_DIVISOR, rayDirX_f));
  assign deltaDistY_f = (rayDirY_f == 0) ? 32'(1<<30) : fixed_abs(fixed_div(FRACTION_DIVISOR, rayDirY_f));
  assign stepX = (rayDirX_f < 0) ? -1 : 1;
  assign stepY = (rayDirY_f < 0) ? -1 : 1;
  assign mapX_init = cast_fix2int(posX_f);
  assign mapY_init = cast_fix2int(posY_f);

  // valid once the walk has stopped stepping (MAP_REQ_X onward, held
  // through CHECK_HIT/RESULT*) - side/sideDist/deltaDist are all frozen by
  // then, so this needs no register of its own.
  assign perpWallDist_now = side ? (sideDistY_f - deltaDistY_f) : (sideDistX_f - deltaDistX_f);

  typedef enum logic[3:0] {
    IDLE, POS_LOAD,
    RAY_INIT, SHOOT,
    MAP_REQ_X, MAP_REQ_Y, MAP_WAIT, CHECK_HIT,
    RESULT0, RESULT1, RESULT2, RESULT3, RESULT4
  } state_t;
  state_t state, next_state;

  logic map_req, result_valid;
  assign map_req      = (state == MAP_REQ_X) || (state == MAP_REQ_Y);
  assign result_valid = (state == RESULT0) || (state == RESULT1) || (state == RESULT2)
                       || (state == RESULT3) || (state == RESULT4);

  assign uio_out = { 4'b0, result_valid, map_req, 2'b0 };

  always_comb begin
    case (state)
      IDLE:      next_state = state_t'(pos_load ? POS_LOAD : (col_req ? RAY_INIT : IDLE));
      POS_LOAD:  next_state = state_t'((load_cnt == 4'd7) ? IDLE : POS_LOAD);
      RAY_INIT:  next_state = MAP_REQ_X;
      MAP_REQ_X: next_state = MAP_REQ_Y;
      MAP_REQ_Y: next_state = MAP_WAIT;
      MAP_WAIT:  next_state = CHECK_HIT;
      CHECK_HIT: next_state = state_t'((tile_latched != 0) ? RESULT0 : SHOOT);
      SHOOT:     next_state = MAP_REQ_X;
      RESULT0:   next_state = RESULT1;
      RESULT1:   next_state = RESULT2;
      RESULT2:   next_state = RESULT3;
      RESULT3:   next_state = RESULT4;
      RESULT4:   next_state = IDLE;
      default:   next_state = IDLE;
    endcase
  end

  // plain continuous assigns, not an always_comb+case on bit-selects of
  // these signals - Icarus doesn't fully support that combination.
  logic unsigned[7:0] mapX_byte, mapY_byte;
  assign mapX_byte = mapX[7:0];
  assign mapY_byte = mapY[7:0];

  assign uo_out = (state == MAP_REQ_X) ? mapX_byte :
                  (state == MAP_REQ_Y) ? mapY_byte :
                  (state == RESULT0)   ? {3'b0, tile_latched, side} :
                  (state == RESULT1)   ? perpWallDist_now[31:24] :
                  (state == RESULT2)   ? perpWallDist_now[23:16] :
                  (state == RESULT3)   ? perpWallDist_now[15:8] :
                  (state == RESULT4)   ? perpWallDist_now[7:0] :
                  8'b0;

  always_ff @(posedge clk) begin
    if (~rst_n || ~ena) begin
      state        <= IDLE;
      load_cnt     <= 0;
      posX_f       <= 0;
      posY_f       <= 0;
      col_r        <= 0;
      mapX         <= 0;
      mapY         <= 0;
      sideDistX_f  <= 0;
      sideDistY_f  <= 0;
      side         <= 0;
      tile_latched <= 0;
    end else begin
      state <= next_state;
      case (state)
        IDLE: begin
          if (pos_load) begin
            load_cnt <= 0;
          end else if (col_req) begin
            col_r <= {24'b0, ui_in};
          end
        end
        POS_LOAD: begin
          load_cnt <= load_cnt + 4'd1;
          case (load_cnt)
            4'd0: posX_f[31:24] <= ui_in;
            4'd1: posX_f[23:16] <= ui_in;
            4'd2: posX_f[15:8]  <= ui_in;
            4'd3: posX_f[7:0]   <= ui_in;
            4'd4: posY_f[31:24] <= ui_in;
            4'd5: posY_f[23:16] <= ui_in;
            4'd6: posY_f[15:8]  <= ui_in;
            4'd7: posY_f[7:0]   <= ui_in;
            default: ;
          endcase
        end
        RAY_INIT: begin
          mapX <= mapX_init;
          mapY <= mapY_init;
          sideDistX_f <= fixed_mul(
                            (rayDirX_f < 0) ? posX_f - cast_int2fix(mapX_init) : cast_int2fix(mapX_init + 1) - posX_f
                            , deltaDistX_f);
          sideDistY_f <= fixed_mul(
                            (rayDirY_f < 0) ? posY_f - cast_int2fix(mapY_init) : cast_int2fix(mapY_init + 1) - posY_f
                            , deltaDistY_f);
          side <= 0;
        end
        SHOOT: begin
          if (sideDistX_f < sideDistY_f) begin
            sideDistX_f <= sideDistX_f + deltaDistX_f;
            mapX <= mapX + 32'(stepX);
            side <= 0;
          end else begin
            sideDistY_f <= sideDistY_f + deltaDistY_f;
            mapY <= mapY + 32'(stepY);
            side <= 1;
          end
        end
        MAP_WAIT: begin
          tile_latched <= ui_in[3:0];
        end
        default: ; // MAP_REQ_X/Y, CHECK_HIT, RESULT* : nothing to register
      endcase
    end
  end

endmodule
