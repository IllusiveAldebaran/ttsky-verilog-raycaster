// This file is public domain, it can be freely copied without restrictions.
// SPDX-License-Identifier: CC0-1.0

// Sequential (restoring) signed division, one quotient bit per cycle,
// instead of a single big combinational divider. Mirrors fixed_div()'s
// semantics from fixed.sv: result = (a << FRACTION_BITS) / b, saturated
// to the signed WIDTH-bit range.
module seq_div #(
  parameter int WIDTH = 16,
  parameter int FRACTION_BITS = 8
)(
  input  logic clk,
  input  logic rst_n,
  input  logic start,
  input  logic signed [WIDTH-1:0] a,
  input  logic signed [WIDTH-1:0] b,
  output logic signed [WIDTH-1:0] quotient,
  output logic busy,
  output logic done
);
  localparam int DIVW = WIDTH + FRACTION_BITS; // width of (a << FRACTION_BITS)
  localparam logic signed [WIDTH-1:0] INT_MAX = {1'b0, {(WIDTH-1){1'b1}}};
  localparam logic signed [WIDTH-1:0] INT_MIN = {1'b1, {(WIDTH-1){1'b0}}};

  // sign/magnitude split - divide unsigned, reapply sign at the end.
  // mag_a/mag_b are unsigned so -32768's magnitude (32768) fits cleanly,
  // unlike fixed_abs's signed result which overflowed on that exact value.
  logic sign_a, sign_b;
  logic unsigned [WIDTH-1:0] mag_a, mag_b;
  assign sign_a = a[WIDTH-1];
  assign sign_b = b[WIDTH-1];
  assign mag_a  = sign_a ? -a : a;
  assign mag_b  = sign_b ? -b : b;

  logic result_sign;
  logic unsigned [DIVW-1:0] dividend_reg;
  logic unsigned [DIVW-1:0] quotient_reg;
  logic unsigned [WIDTH:0]  mag_b_reg;
  logic signed   [WIDTH+1:0] R;
  logic [$clog2(DIVW)-1:0] bit_cnt;

  // one division step: bring down the next dividend bit, try subtracting
  // the divisor - restore (undo) if that went negative.
  logic signed [WIDTH+1:0] shifted_R;
  logic signed [WIDTH+1:0] trial;
  assign shifted_R = (R <<< 1) | {{(WIDTH+1){1'b0}}, dividend_reg[DIVW-1]};
  assign trial = shifted_R - {1'b0, mag_b_reg};

  // apply the sign back and saturate, same policy as fixed_div
  logic signed [DIVW:0] signed_q;
  assign signed_q = result_sign ? -{1'b0, quotient_reg} : {1'b0, quotient_reg};

  typedef enum logic[1:0] {DIV_IDLE, DIV_RUN, DIV_DONE} div_state_t;
  div_state_t state;

  always_ff @(posedge clk) begin
    if (~rst_n) begin
      state    <= DIV_IDLE;
      busy     <= 0;
      done     <= 0;
      quotient <= 0;
    end else begin
      done <= 0; // done is a one-cycle pulse
      case (state)
        DIV_IDLE: begin
          if (start) begin
            if (b == 0) begin
              quotient <= (a >= 0) ? INT_MAX : INT_MIN;
              done     <= 1;
            end else begin
              result_sign  <= sign_a ^ sign_b;
              dividend_reg <= {mag_a, {FRACTION_BITS{1'b0}}};
              mag_b_reg    <= {1'b0, mag_b};
              quotient_reg <= 0;
              R            <= 0;
              bit_cnt      <= DIVW - 1;
              busy         <= 1;
              state        <= DIV_RUN;
            end
          end
        end
        DIV_RUN: begin
          if (trial >= 0) begin
            R            <= trial;
            quotient_reg <= {quotient_reg[DIVW-2:0], 1'b1};
          end else begin
            R            <= shifted_R; // restore: undo the subtraction
            quotient_reg <= {quotient_reg[DIVW-2:0], 1'b0};
          end
          dividend_reg <= dividend_reg << 1;
          if (bit_cnt == 0) begin
            state <= DIV_DONE;
          end else begin
            bit_cnt <= bit_cnt - 1;
          end
        end
        DIV_DONE: begin
          if (signed_q > $signed({{(DIVW+1-WIDTH){1'b0}}, INT_MAX}))
            quotient <= INT_MAX;
          else if (signed_q < $signed({{(DIVW+1-WIDTH){1'b1}}, INT_MIN}))
            quotient <= INT_MIN;
          else
            quotient <= signed_q[WIDTH-1:0];
          busy  <= 0;
          done  <= 1;
          state <= DIV_IDLE;
        end
        default: state <= DIV_IDLE;
      endcase
    end
  end
endmodule
