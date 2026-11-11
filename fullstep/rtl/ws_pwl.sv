// Piecewise-linear tanh of spec §3.1 (golden.fixed.tanh_fx), pipelined: Q4.11 in (17-bit signed, so
// that sigmoid's rnd(v, 1) also fits), Q0.15 out, 4 cycles after the input.
//   P0  a = |x|, sign
//   P1  i = a >> 7, off = a & 127, (base, slope) = ROM[min(i, 127)], saturate flag i >= 128
//   P2  mag = base + rnd(slope * off, 11)
//   P3  m = sat ? 32767 : min(mag, 32767); y = sign ? -m : m
`default_nettype none
module ws_pwl (
  input  wire               clk,
  input  wire signed [16:0] x,
  output logic signed [15:0] y
);
  // P0
  logic [16:0] a0;
  logic        n0;
  always_ff @(posedge clk) begin
    a0 <= x[16] ? 17'(-x) : 17'(x);
    n0 <= x[16];
  end

  // P1
  logic [14:0] base, slope;
  ws_tanh_rom u_rom (.idx(a0[13:7]), .base, .slope);
  logic [14:0] base1, slope1;
  logic [6:0]  off1;
  logic        sat1, n1;
  always_ff @(posedge clk) begin
    base1 <= base;
    slope1 <= slope;
    off1 <= a0[6:0];
    sat1 <= |a0[16:14];
    n1 <= n0;
  end

  // P2
  logic [21:0] so;
  always_comb so = slope1 * off1;
  logic [15:0] mag2;
  logic        sat2, n2;
  always_ff @(posedge clk) begin
    mag2 <= 16'(base1) + 16'((so + 22'd1024) >> 11);
    sat2 <= sat1;
    n2 <= n1;
  end

  // P3
  logic [15:0] m;
  always_comb m = (sat2 || mag2[15]) ? 16'd32767 : mag2;
  always_ff @(posedge clk) y <= n2 ? -$signed(m) : $signed(m);
endmodule
`default_nettype wire
