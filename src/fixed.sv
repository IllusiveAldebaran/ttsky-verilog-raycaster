
// Binary Functions
function automatic logic signed [15:0] fixed_mul(logic signed [15:0] a, logic signed [15:0] b);
  localparam int FRACTION_BITS = 8;
  logic signed [31:0] intermediate;
  intermediate = (32'(a) * 32'(b)) >>> FRACTION_BITS;
  fixed_mul = intermediate[15:0];
endfunction

function automatic logic signed [15:0] fixed_div(logic signed [15:0] a, logic signed [15:0] b);
  localparam int FRACTION_BITS = 8;
  // mimicking the signed int32 MAX/MIN in C
  localparam logic signed [15:0] INT16_MAX = 16'h7FFF;
  localparam logic signed [15:0] INT16_MIN = 16'h8000;
  logic signed [63:0] intermediate;

  if (b == 0)
    fixed_div = (a >= 0) ? INT16_MAX : INT16_MIN;
  else begin
    intermediate = (32'(a) <<< FRACTION_BITS) / 32'(b);

    if (intermediate > 32'(INT16_MAX))
      fixed_div = INT16_MAX;
    else if (intermediate < 32'(INT16_MIN))
      fixed_div = INT16_MIN;
    else
      fixed_div = intermediate[15:0];
  end
endfunction

// Unary Functions

function automatic logic signed [15:0] fixed_abs(logic signed [15:0] a);
  // Blows up with this
  //fixed_abs = (a >= 0) ? a : -a;
  fixed_abs = (a == 16'sh8000) ? 16'sh7FFF : (a >= 0) ? a : -a;
endfunction

function automatic logic signed[15:0] cast_int2fix(logic signed [15:0] a);
  localparam int FRACTION_BITS = 8;
  cast_int2fix = a << FRACTION_BITS;
endfunction

function automatic logic signed[15:0] cast_fix2int(logic signed [15:0] a);
  localparam int FRACTION_BITS = 8;
  cast_fix2int = a >> FRACTION_BITS;
endfunction
