// This file is public domain, it can be freely copied without restrictions.
// SPDX-License-Identifier: CC0-1.0

// Sequential fixed-point multiply: product = fixed_mul(a, b), built from a
// plain shift-and-add accumulator instead of a combinational WIDTHxWIDTH
// multiplier array - no multiplication hardware anywhere in this module.
//
// Specialized for dda.sv's one real call site (raySharedMul): both operands
// are provably non-negative there - a is always a fractional tile offset
// (posX_f/posY_f minus a map boundary, in [0, FRACTION_DIVISOR)) and b is
// always fixed_abs()'d (deltaDistX_f/deltaDistY_f) - so there's no sign to
// track, no magnitude conversion, no rounding-direction correction. a is
// also only A_BITS wide in practice (not the full WIDTH), so the loop only
// needs A_BITS cycles, one bit of a per cycle, least-significant first.
module seq_mul #(
  parameter int WIDTH = 16,
  parameter int FRACTION_BITS = 8,
  parameter int A_BITS = 9
)(
  input  logic clk,
  input  logic rst_n,
  input  logic start,
  input  logic unsigned [A_BITS-1:0] a,
  input  logic unsigned [WIDTH-1:0]  b,
  output logic signed [WIDTH-1:0] product,
  output logic done
);
  localparam int PRODW = A_BITS + WIDTH; // width of the full unsigned product

  logic unsigned [PRODW-1:0] acc;
  logic unsigned [PRODW-1:0] b_shifted;
  logic [$clog2(A_BITS)-1:0] bit_cnt;

  logic multiplier_i0, multiplier_i1, multiplier_i2;
  logic booth_single, booth_double, booth_neg, booth_active;
  assign booth_single = multiplier_i0^multiplier_i1;
  assign booth_double = ~(multiplier_i0^multiplier_i1)&(multiplier_i1^multiplier_i2);
  assign booth_neg    = multiplier_i2;
  assign booth_active = booth_single | booth_double;

  logic unsigned [PRODW-1:0] booth_mag;
  logic unsigned [PRODW-1:0] partial_product;
  logic partial_carry;

  typedef enum logic[1:0] {MUL_IDLE, MUL_RUN, MUL_DONE} mul_state_t;
  mul_state_t state;

  always_comb begin
    multiplier_i0 = (bit_cnt == 0) ? 1'b0 : a[bit_cnt - 1];
    multiplier_i1 = a[bit_cnt];
    multiplier_i2 = (bit_cnt == A_BITS-1) ? 1'b0 : a[bit_cnt+1];

    // the x2^bit_cnt part is already baked into b_shifted itself (it's
    // shifted left by 2 every cycle below) - "double" only ever needs one
    // more fixed 1-bit shift on top of that, not a variable-amount shifter
    booth_mag = booth_double ? (b_shifted << 1) : b_shifted;

    // invert + carry-in instead of a separate two's-complement negate:
    // acc + ~mag + 1 == acc - mag, reusing the accumulate adder's carry-in
    // pin instead of a second adder just to negate booth_mag first
    partial_product = booth_active ? (booth_neg ? ~booth_mag : booth_mag) : '0;
    partial_carry    = booth_active & booth_neg;
  end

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
            acc       <= 0;
            b_shifted <= PRODW'(b);
            bit_cnt   <= 0;
            state     <= MUL_RUN;
          end
        end
        MUL_RUN: begin
          acc       <= acc + partial_product + partial_carry;
          b_shifted <= b_shifted << 2;
          if (bit_cnt == A_BITS-1) begin
            state <= MUL_DONE;
          end else begin
            bit_cnt <= bit_cnt + 2;
          end
        end
        MUL_DONE: begin
          // acc is always non-negative here, so a plain shift is exactly
          // what fixed_mul's signed >>> does for a non-negative value -
          // no rounding-direction correction needed.
          product <= acc >> FRACTION_BITS;
          done    <= 1;
          state   <= MUL_IDLE;
        end
        default: state <= MUL_IDLE;
      endcase
    end
  end
endmodule
