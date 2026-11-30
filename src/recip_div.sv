// This file is public domain, it can be freely copied without restrictions.
// SPDX-License-Identifier: CC0-1.0

// Sequential (restoring) reciprocal: result = (1.0 << FRACTION_BITS) / b,
// saturated to the signed WIDTH-bit range. One quotient bit per cycle.
//
// This is seq_div.sv specialized for dda.sv's only actual call shape -
// the numerator is always exactly FRACTION_DIVISOR (1.0 in this fixed
// point format), never a variable. That lets the whole sign/magnitude
// dance on the numerator collapse to nothing: no sign_a, no mag_a
// conditional-negate, no XOR to combine two signs - the dividend is
// always the same fixed bit pattern and the result's sign is just b's.
//
// b itself is also narrower than it looks: see the DIVISOR_BITS comment
// below - |b| must stay within dda.sv's real rayDir range (+-1.67ish),
// not the full WIDTH-bit range, or it silently wraps.
module recip_div #(
  parameter int WIDTH = 16,
  parameter int FRACTION_BITS = 8
)(
  input  logic clk,
  input  logic rst_n,
  input  logic start,
  input  logic signed [WIDTH-1:0] b,
  output logic signed [WIDTH-1:0] quotient,
  output logic done
);
  localparam logic signed [WIDTH-1:0] INT_MAX = {1'b0, {(WIDTH-1){1'b1}}};
  localparam logic signed [WIDTH-1:0] INT_MIN = {1'b1, {(WIDTH-1){1'b0}}};
  // The numerator's shifted dividend {NUMERATOR, FRACTION_BITS'b0} is a
  // (WIDTH+FRACTION_BITS)-bit value with exactly one set bit, at position
  // 2*FRACTION_BITS, and nothing above that bit ever matters - every
  // iteration before it arrives is provably a no-op (R stays 0, the
  // quotient bit shifted in is always 0), so the loop starts there
  // directly instead of spending WIDTH cycles counting through known-zero
  // leading bits. The quotient only ever needs to store what's at or
  // below that position - QW bits, not the full WIDTH+FRACTION_BITS.
  localparam int NUMERATOR_BIT_POS = 2*FRACTION_BITS;
  localparam int QW = NUMERATOR_BIT_POS + 1;

  // dda.sv's one real caller only ever passes rayDirX_f/rayDirY_f here,
  // which is bounded to roughly +-1.67 in this Q8.8 format (a unit
  // direction component, +-1.0, plus the camera plane's contribution,
  // +-0.664 at the screen edges) - about 426 max magnitude, not the full
  // WIDTH-bit range. The divisor's own datapath (not the quotient, which
  // still needs the full WIDTH bits since 1/b can blow up) is sized to
  // that bound instead of WIDTH.
  localparam int DIVISOR_BITS = 9;

  logic sign_b;
  logic unsigned [WIDTH-1:0] mag_b_full;
  logic unsigned [DIVISOR_BITS-1:0] mag_b;
  assign sign_b     = b[WIDTH-1];
  assign mag_b_full = sign_b ? -b : b;
  assign mag_b      = mag_b_full[DIVISOR_BITS-1:0];

  logic result_sign;
  logic unsigned [QW-1:0] quotient_reg;
  logic unsigned [DIVISOR_BITS:0]   mag_b_reg;
  logic signed   [DIVISOR_BITS+1:0] R;
  logic [$clog2(QW)-1:0] bit_cnt;

  logic incoming_bit;
  assign incoming_bit = (bit_cnt == NUMERATOR_BIT_POS);

  // one division step: bring down the next dividend bit, try subtracting
  // the divisor - restore (undo) if that went negative.
  logic signed [DIVISOR_BITS+1:0] shifted_R;
  logic signed [DIVISOR_BITS+1:0] trial;
  assign shifted_R = (R <<< 1) | {{(DIVISOR_BITS+1){1'b0}}, incoming_bit};
  assign trial = shifted_R - {1'b0, mag_b_reg};

  // apply the sign back and saturate, same policy as fixed_div
  logic signed [QW:0] signed_q;
  assign signed_q = result_sign ? -{1'b0, quotient_reg} : {1'b0, quotient_reg};

  typedef enum logic[1:0] {DIV_IDLE, DIV_RUN, DIV_DONE} div_state_t;
  div_state_t state;

  always_ff @(posedge clk) begin
    if (~rst_n) begin
      state    <= DIV_IDLE;
      done     <= 0;
      quotient <= 0;
    end else begin
      done <= 0; // done is a one-cycle pulse
      case (state)
        DIV_IDLE: begin
          if (start) begin
            if (b == 0) begin
              quotient <= INT_MAX; // numerator is always positive
              done     <= 1;
            end else begin
              result_sign  <= sign_b; // numerator's sign is always 0
              mag_b_reg    <= {1'b0, mag_b};
              quotient_reg <= 0;
              R            <= 0;
              bit_cnt      <= NUMERATOR_BIT_POS;
              state        <= DIV_RUN;
            end
          end
        end
        DIV_RUN: begin
          if (trial >= 0) begin
            R            <= trial;
            quotient_reg <= {quotient_reg[QW-2:0], 1'b1};
          end else begin
            R            <= shifted_R; // restore: undo the subtraction
            quotient_reg <= {quotient_reg[QW-2:0], 1'b0};
          end
          if (bit_cnt == 0) begin
            state <= DIV_DONE;
          end else begin
            bit_cnt <= bit_cnt - 1;
          end
        end
        DIV_DONE: begin
          if (signed_q > $signed({{(QW+1-WIDTH){1'b0}}, INT_MAX}))
            quotient <= INT_MAX;
          else if (signed_q < $signed({{(QW+1-WIDTH){1'b1}}, INT_MIN}))
            quotient <= INT_MIN;
          else
            quotient <= signed_q[WIDTH-1:0];
          done  <= 1;
          state <= DIV_IDLE;
        end
        default: state <= DIV_IDLE;
      endcase
    end
  end
endmodule
