// This file is public domain, it can be freely copied without restrictions.
// SPDX-License-Identifier: CC0-1.0

// Sequential fixed-point multiply: product = fixed_mul(a, b), computed one
// byte of b at a time instead of a full WIDTHxWIDTH combinational array.
//
// Any 16-bit two's complement b splits exactly as b = sext(b_hi)*256 + b_lo,
// treating b_hi (b[15:8]) as a signed byte and b_lo (b[7:0]) as unsigned -
// so a*b = a*b_lo + (a*b_hi<<8), computed as two narrower signed multiplies
// (a times a 9-bit signed operand each) summed together. No sign/magnitude
// conversion needed, so no rounding-direction correction either - it's the
// exact same product as a single WIDTHxWIDTH multiply, just built from a
// WIDTHx9 array reused across 2 cycles instead of a WIDTHxWIDTH array.
module seq_mul #(
  parameter int WIDTH = 16,
  parameter int FRACTION_BITS = 8
)(
  input  logic clk,
  input  logic rst_n,
  input  logic start,
  input  logic signed [WIDTH-1:0] a,
  input  logic signed [WIDTH-1:0] b,
  output logic signed [WIDTH-1:0] product,
  output logic done
);
  localparam int PARTW = WIDTH + 9; // a(WIDTH) * 9-bit signed byte operand
  localparam int FULLW = PARTW + 8; // wide enough for the full WIDTHxWIDTH product

  logic signed [WIDTH-1:0] a_reg;
  logic unsigned [7:0] b_lo;
  logic signed   [7:0] b_hi;
  assign b_lo = b[7:0];
  assign b_hi = b[WIDTH-1:8];

  // the shared WIDTHx9 multiplier - low byte (zero-extended, so always
  // non-negative) on the first pass, high byte (sign-extended) on the
  // second, instead of one WIDTHxWIDTH array.
  logic signed [8:0] mul_operand;
  logic signed [PARTW-1:0] partial;
  assign partial = a_reg * mul_operand;

  logic signed [PARTW-1:0] partial_lo_reg;
  logic signed [FULLW-1:0] full_sum;
  assign full_sum = FULLW'(partial_lo_reg) + (FULLW'(partial) <<< 8);

  typedef enum logic[1:0] {MUL_IDLE, MUL_LO, MUL_HI} mul_state_t;
  mul_state_t state;

  assign mul_operand = (state == MUL_LO) ? $signed({1'b0, b_lo}) : $signed({b_hi[7], b_hi});

  always_ff @(posedge clk) begin
    if (~rst_n) begin
      state   <= MUL_IDLE;
      done    <= 0;
      product <= 0;
    end else begin
      done <= 0;
      case (state)
        MUL_IDLE: begin
          if (start) begin
            a_reg <= a;
            state <= MUL_LO;
          end
        end
        MUL_LO: begin
          partial_lo_reg <= partial; // a*b_lo, true value, no shift yet
          state <= MUL_HI;
        end
        MUL_HI: begin
          // full_sum is a*b_lo + (a*b_hi<<8), i.e. the exact a*b product -
          // shift right by FRACTION_BITS and truncate, same as fixed_mul.
          product <= full_sum >>> FRACTION_BITS;
          done    <= 1;
          state   <= MUL_IDLE;
        end
        default: state <= MUL_IDLE;
      endcase
    end
  end
endmodule
