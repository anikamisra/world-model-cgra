// GRU gating unit of the weight-stationary block (fullstep/docs/04_ws_block.md §4): one output per
// cycle, fully pipelined, bit-exact with golden.fixed.kernel_fx. Gn = n cycles after the output's three
// accumulators are presented (G0, from the drain of lane 0).
//   G0      pre = sat16(rnd(acc, 13)) for r, c, u; read h[j]
//   G1      t = rnd(pre, 1) for r and u (sigmoid input); h[j] arrives
//   G1-G4   tanh PWL of t_r, t_u (ws_pwl: P0 in G1 ... P3 in G4)
//   G5      r, u = sat16(rnd(y, 1) + 0.5)
//   G6      r * pre_c as two halves: r * pre_c[7:0], r * pre_c[15:8]
//   G7      rc = sat16(rnd(sum of the halves, 15))
//   G8-G11  c = tanh PWL of rc
//   G12     d = c - h
//   G13     u * d as two halves: u * d[7:0], u * d[16:8]
//   G14     p = sum of the halves
//   G15     h' = sat16(h + rnd(p, 15))  -> h write port registers (the write lands at the end of G16)
`default_nettype none
module ws_gate (
  input  wire        clk,
  input  wire        rst,
  input  wire        in_valid,
  input  wire        in_last,      // the step's last output: wlast rises with its h write
  input  wire [5:0]  in_j,
  input  wire [31:0] acc_r,
  input  wire [31:0] acc_c,
  input  wire [31:0] acc_u,
  output wire [5:0]  h_raddr,      // G0
  input  wire [15:0] h_rdata,      // G1
  output logic       h_we,
  output logic [5:0] h_waddr,
  output logic [15:0] h_wdata,
  output logic       wlast
);
  localparam int D = 15;  // valid/last/j pipeline: index n holds stage Gn's registers (end of G(n-1))

  function automatic logic signed [15:0] sat16(input logic signed [33:0] v);
    sat16 = (v > 34'sd32767) ? 16'sd32767 : (v < -34'sd32768) ? -16'sd32768 : v[15:0];
  endfunction

  logic        v [1:D];
  logic        l [1:D];
  logic [5:0]  j [1:D];
  always_ff @(posedge clk) begin
    for (int n = 2; n <= D; n++) begin
      j[n] <= j[n-1];
      l[n] <= l[n-1];
    end
    j[1] <= in_j;
    l[1] <= in_last;
    if (rst) begin
      for (int n = 1; n <= D; n++) v[n] <= 1'b0;
    end else begin
      v[1] <= in_valid;
      for (int n = 2; n <= D; n++) v[n] <= v[n-1];
    end
  end
  assign h_raddr = in_j;

  // G0: requantize
  logic signed [15:0] pre_r1, pre_c1, pre_u1;
  always_ff @(posedge clk) begin
    pre_r1 <= sat16((34'($signed(acc_r)) + 34'sd4096) >>> 13);
    pre_c1 <= sat16((34'($signed(acc_c)) + 34'sd4096) >>> 13);
    pre_u1 <= sat16((34'($signed(acc_u)) + 34'sd4096) >>> 13);
  end

  // G1: sigmoid input; h arrives
  logic signed [16:0] t_r, t_u;
  always_comb begin
    t_r = (17'(pre_r1) + 17'sd1) >>> 1;
    t_u = (17'(pre_u1) + 17'sd1) >>> 1;
  end
  logic signed [15:0] y_r, y_u;   // valid in G5
  ws_pwl u_pwl_r (.clk, .x(t_r), .y(y_r));
  ws_pwl u_pwl_u (.clk, .x(t_u), .y(y_u));

  // pre_c and h ride along: pre_c to G6, h to G14
  logic signed [15:0] pre_c [2:6];
  logic signed [15:0] h [2:15];
  always_ff @(posedge clk) begin
    pre_c[2] <= pre_c1;
    for (int n = 3; n <= 6; n++) pre_c[n] <= pre_c[n-1];
    h[2] <= h_rdata;
    for (int n = 3; n <= 15; n++) h[n] <= h[n-1];
  end

  // G5: sigmoid output
  logic signed [16:0] s_r, s_u;
  always_comb begin
    s_r = (17'(y_r) + 17'sd1) >>> 1;
    s_u = (17'(y_u) + 17'sd1) >>> 1;
  end
  logic signed [15:0] r6;
  logic signed [15:0] u [6:13];
  always_ff @(posedge clk) begin
    r6 <= sat16(34'(s_r) + 34'sd16384);
    u[6] <= sat16(34'(s_u) + 34'sd16384);
    for (int n = 7; n <= 13; n++) u[n] <= u[n-1];
  end

  // G6: r * pre_c in two halves
  logic signed [24:0] prc_lo7;
  logic signed [23:0] prc_hi7;
  always_ff @(posedge clk) begin
    prc_lo7 <= r6 * $signed({1'b0, pre_c[6][7:0]});
    prc_hi7 <= r6 * $signed(pre_c[6][15:8]);
  end

  // G7: rc
  logic signed [15:0] rc8;
  always_ff @(posedge clk)
    rc8 <= sat16((34'(prc_hi7) * 34'sd256 + 34'(prc_lo7) + 34'sd16384) >>> 15);

  // G8-G11: c = tanh(rc), valid in G12
  logic signed [15:0] c12;
  ws_pwl u_pwl_c (.clk, .x(17'(rc8)), .y(c12));

  // G12: d = c - h
  logic signed [16:0] d13;
  always_ff @(posedge clk) d13 <= 17'(c12) - 17'(h[12]);

  // G13: u * d in two halves
  logic signed [24:0] p_lo14;
  logic signed [24:0] p_hi14;
  always_ff @(posedge clk) begin
    p_lo14 <= u[13] * $signed({1'b0, d13[7:0]});
    p_hi14 <= u[13] * $signed(d13[16:8]);
  end

  // G14: p
  logic signed [33:0] p15;
  always_ff @(posedge clk) p15 <= 34'(p_hi14) * 34'sd256 + 34'(p_lo14);

  // G15: h' -> write port registers
  always_ff @(posedge clk) begin
    h_wdata <= sat16(34'(h[15]) + ((p15 + 34'sd16384) >>> 15));
    h_waddr <= j[15];
    if (rst) begin
      h_we <= 1'b0;
      wlast <= 1'b0;
    end else begin
      h_we <= v[15];
      wlast <= v[15] && l[15];
    end
  end
endmodule
`default_nettype wire
