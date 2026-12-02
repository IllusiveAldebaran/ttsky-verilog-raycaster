// This file is public domain, it can be freely copied without restrictions.
// SPDX-License-Identifier: CC0-1.0

// Combined sequential divide/multiply unit: recip_div and seq_mul merged
// into one shared pair of shift registers + one adder/subtractor, instead
// of each paying for its own. They're never active at the same time in
// dda.sv (DIV_X/DIV_Y vs RAY_INIT/RAY_INIT2), so there's no reason to keep
// two separate register files alive - this one just reinterprets the same
// bits differently depending on `op`.
//
// DIVIDE (op=1): reg_hi holds the restoring-division remainder R (only its
// low DIVISOR_BITS+2 bits are ever nonzero), reg_lo holds the growing
// quotient (only its low QW bits are used) - same algorithm as
// recip_div.sv, same NUMERATOR_BIT_POS shortcut, same restore-on-negative
// step, just written into the wider shared registers.
//
// MULTIPLY (op=0): reg_hi holds the running product accumulator, reg_lo
// holds the shifting copy of the multiplicand - same algorithm as
// seq_mul.sv. Both operands at dda.sv's one real call site are provably
// non-negative, so there's no sign handling on this side.
//
// bit_cnt counts in opposite directions for the two modes (down from
// NUMERATOR_BIT_POS for divide, up to A_BITS-1 for multiply) since that's
// what each original algorithm did - sharing the register doesn't require
// sharing the counting direction.
module seq_alu #(
  parameter int WIDTH = 16,
  parameter int FRACTION_BITS = 8,
  parameter int A_BITS = 9,
  parameter int DIVISOR_BITS = 9
)(
  input  logic clk,
  input  logic rst_n,
  input  logic start,
  input  logic op, // 0 = multiply, 1 = divide
  input  logic unsigned [A_BITS-1:0] a,       // multiply: multiplier bits
  input  logic signed   [WIDTH-1:0]  mul_b,   // multiply: multiplicand (always >= 0 at the real call site)
  input  logic signed   [WIDTH-1:0]  div_b,   // divide: divisor
  output logic signed   [WIDTH-1:0]  result,  // product or quotient
  output logic done
);
  localparam int OP_MUL = 0;
  localparam int OP_DIV = 1;

  localparam logic signed [WIDTH-1:0] INT_MAX = {1'b0, {(WIDTH-1){1'b1}}};
  localparam logic signed [WIDTH-1:0] INT_MIN = {1'b1, {(WIDTH-1){1'b0}}};

  // divide-side constants, same derivation as recip_div.sv
  localparam int NUMERATOR_BIT_POS = 2*FRACTION_BITS;
  localparam int QW = NUMERATOR_BIT_POS + 1;

  // multiply-side constant, same derivation as seq_mul.sv
  localparam int PRODW = A_BITS + WIDTH;

  // one shared register pair, sized for whichever mode needs more (always
  // multiply here: PRODW=25 > QW=17 and > DIVISOR_BITS+2=11)
  localparam int REGW = (PRODW > QW) ? PRODW : QW;

  logic signed   [REGW-1:0] reg_hi; // R (divide) / acc (multiply)
  logic unsigned [REGW-1:0] reg_lo; // quotient (divide) / b_shifted (multiply)

  logic unsigned [DIVISOR_BITS:0] mag_b_reg; // divide only
  logic result_sign;                         // divide only

  localparam int CNT_W = (NUMERATOR_BIT_POS > (A_BITS-1)) ? $clog2(NUMERATOR_BIT_POS+1) : $clog2(A_BITS);
  logic [CNT_W-1:0] bit_cnt;

  logic incoming_bit;
  assign incoming_bit = (bit_cnt == NUMERATOR_BIT_POS);

  logic signed [REGW-1:0] shifted_hi_div;
  logic signed [REGW-1:0] trial_div;
  assign shifted_hi_div = (reg_hi <<< 1) | {{(REGW-1){1'b0}}, incoming_bit};
  assign trial_div      = shifted_hi_div - $signed({{(REGW-DIVISOR_BITS-1){1'b0}}, mag_b_reg});

  logic a_bit_mul;
  assign a_bit_mul = a[bit_cnt[$clog2(A_BITS)-1:0]];

  logic unsigned [WIDTH-1:0] div_mag_full;
  logic unsigned [DIVISOR_BITS-1:0] div_mag;
  assign div_mag_full = div_b[WIDTH-1] ? -div_b : div_b;
  assign div_mag      = div_mag_full[DIVISOR_BITS-1:0];

  logic signed [QW:0] signed_q;
  assign signed_q = result_sign ? -{1'b0, reg_lo[QW-1:0]} : {1'b0, reg_lo[QW-1:0]};

  typedef enum logic[1:0] {ALU_IDLE, ALU_RUN, ALU_DONE} alu_state_t;
  alu_state_t state;

  always_ff @(posedge clk) begin
    if (~rst_n) begin
      state  <= ALU_IDLE;
      done   <= 0;
      result <= 0;
    end else begin
      done <= 0;
      case (state)
        ALU_IDLE: begin
          if (start) begin
            if (op == OP_DIV) begin
              if (div_b == 0) begin
                result <= INT_MAX; // numerator is always positive
                done   <= 1;
              end else begin
                result_sign <= div_b[WIDTH-1];
                mag_b_reg   <= {1'b0, div_mag};
                reg_hi      <= 0;
                reg_lo      <= 0;
                bit_cnt     <= NUMERATOR_BIT_POS[CNT_W-1:0];
                state       <= ALU_RUN;
              end
            end else begin
              reg_hi  <= 0;
              reg_lo  <= REGW'(mul_b);
              bit_cnt <= 0;
              state   <= ALU_RUN;
            end
          end
        end
        ALU_RUN: begin
          if (op == OP_DIV) begin
            if (trial_div >= 0) begin
              reg_hi <= trial_div;
              reg_lo <= {reg_lo[REGW-2:0], 1'b1};
            end else begin
              reg_hi <= shifted_hi_div;
              reg_lo <= {reg_lo[REGW-2:0], 1'b0};
            end
            if (bit_cnt == 0) state <= ALU_DONE;
            else               bit_cnt <= bit_cnt - 1'b1;
          end else begin
            if (a_bit_mul) reg_hi <= reg_hi + $signed({1'b0, reg_lo});
            reg_lo <= reg_lo << 1;
            if (bit_cnt == A_BITS-1) state <= ALU_DONE;
            else                     bit_cnt <= bit_cnt + 1'b1;
          end
        end
        ALU_DONE: begin
          if (op == OP_DIV) begin
            if (signed_q > $signed({{(QW+1-WIDTH){1'b0}}, INT_MAX}))
              result <= INT_MAX;
            else if (signed_q < $signed({{(QW+1-WIDTH){1'b1}}, INT_MIN}))
              result <= INT_MIN;
            else
              result <= signed_q[WIDTH-1:0];
          end else begin
            // reg_hi is always non-negative here, so a plain shift is
            // exactly what fixed_mul's signed >>> does for a non-negative
            // value - no rounding-direction correction needed.
            result <= (reg_hi >> FRACTION_BITS);
          end
          done  <= 1;
          state <= ALU_IDLE;
        end
        default: state <= ALU_IDLE;
      endcase
    end
  end
endmodule
