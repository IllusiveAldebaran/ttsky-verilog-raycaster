
// Binary Functions
function automatic logic signed [31:0] fixed_mul(logic signed [31:0] a, logic signed [31:0] b);
  localparam int FRACTION_BITS = 16;
  logic signed [63:0] intermediate;
  intermediate = (64'(a) * 64'(b)) >>> FRACTION_BITS;
  fixed_mul = intermediate[31:0];
endfunction

function automatic logic signed [31:0] fixed_div(logic signed [31:0] a, logic signed [31:0] b);
  localparam int FRACTION_BITS = 16;
  // mimicking the signed int32 MAX/MIN in C
  localparam logic signed [31:0] INT32_MAX = 32'h7FFFFFFF;
  localparam logic signed [31:0] INT32_MIN = 32'h80000000;
  logic signed [63:0] intermediate;

  if (b == 0)
    fixed_div = (a >= 0) ? INT32_MAX : INT32_MIN;
  else begin
    intermediate = (64'(a) <<< FRACTION_BITS) / 64'(b);

    if (intermediate > 64'(INT32_MAX))
      fixed_div = INT32_MAX;
    else if (intermediate < 64'(INT32_MIN))
      fixed_div = INT32_MIN;
    else
      fixed_div = intermediate[31:0];
  end
endfunction

// Unary Functions

function automatic logic signed [31:0] fixed_abs(logic signed [31:0] a);
  fixed_abs = (a >= 0) ? a : -a;
endfunction

function automatic logic signed[31:0] cast_int2fix(logic signed [31:0] a);
  localparam int FRACTION_BITS = 16;
  cast_int2fix = a << FRACTION_BITS;
endfunction

function automatic logic signed[31:0] cast_fix2int(logic signed [31:0] a);
  localparam int FRACTION_BITS = 16;
  cast_fix2int = a >> FRACTION_BITS;
endfunction
