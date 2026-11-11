// Weight-stationary GRU block (fullstep/docs/04_ws_block.md): a drop-in replacement for main's
// rtl/gru_block.sv (same ports, host address map and start/busy/done protocol, spec §3.4), built as a
// 4x4 array of MAC PEs, each with a private weight bank, plus a pipelined gating unit.
//
// Organization (B = 64, LANES = 16):
//   * Output j of gate g (column g*B + j) is computed by lane j % 16 in group q = j / 16.
//   * Bank word q*195 + 3*k + g of lane l holds b[g*B + j] (k = 0, the bias row) or W[k-1][g*B + j]
//     (k = 1..64), j = 16q + l. The host writes W and b at main's addresses; the decode below places them.
//   * A step issues words c = 0..779 to all banks at once (g fastest, then k, then q) and broadcasts x[k-1]
//     (or 1.0 = 2048 in Q4.11 for the bias row, so b * 2048 = b << 11). Each PE accumulates into its
//     accumulator g (a rotating ring, ws_pe); after a group's last word the 16 lanes' {r, c, u} are latched into the
//     drain chain, which feeds the gating unit one output per cycle while the next group runs.
//   * The gating unit (ws_gate) reads h[j] and writes h'[j] in place; done follows the last write.
// Pipeline from issue (cycle k): bank and x read (k+1), w and x registers (k+2), product halves (k+3),
// product (k+4), accumulate (end of k+4), drain load (end of k+5); drain lane 0 enters the gating unit
// at k+6.
//
// Host port (spec §3.4): word addresses as gru_params_pkg; read data one cycle after the address; writes
// while busy are ignored; out-of-map reads return 0. Deviation (doc §5, D1): the tanh table is a ROM
// (ws_tanh_rom), so writes to its region are accepted and ignored and reads of it return 0.
`default_nettype none
module ws_gru_block #(
  parameter int B = gru_params_pkg::B
) (
  input  wire                                  clk,
  input  wire                                  rst,
  input  wire [gru_params_pkg::ADDR_BITS-1:0]  host_addr,
  input  wire [15:0]                           host_wdata,
  input  wire                                  host_we,
  output logic [15:0]                          host_rdata,
  input  wire                                  start,
  output logic                                 busy,
  output logic                                 done
);
  localparam int LANES = 16;
  localparam int GROUPS = B / LANES;          // 4
  localparam int ROWS = B + 1;                // bias row + B weight rows
  localparam int GROUP_WORDS = 3 * ROWS;      // 195
  localparam int BANK_WORDS = GROUPS * GROUP_WORDS;  // 780
  localparam int BAW = $clog2(BANK_WORDS);    // 10
  localparam int AB = gru_params_pkg::ADDR_BITS;
  localparam logic [AB-1:0] A_B = AB'(gru_params_pkg::ADDR_B);
  localparam logic [AB-1:0] A_X = AB'(gru_params_pkg::ADDR_X);
  localparam logic [AB-1:0] A_H = AB'(gru_params_pkg::ADDR_H);
  localparam logic [AB-1:0] A_T = AB'(gru_params_pkg::ADDR_TANH);
  localparam logic [AB-1:0] A_END = AB'(gru_params_pkg::ADDR_WORDS);
  localparam logic [15:0] X_ONE = 16'(1 << gru_params_pkg::X_FRAC);  // bias-row input, 1.0 in Q4.11

  if (B != 64 || gru_params_pkg::BIAS_SHIFT != gru_params_pkg::X_FRAC) begin : g_check
    $error("ws_gru_block: the address decode is written for B = 64 and BIAS_SHIFT = X_FRAC");
  end

  function automatic logic [BAW-1:0] group_base(input logic [1:0] q);
    group_base = BAW'(q) * BAW'(GROUP_WORDS);
  endfunction

  // ---------------------------------------------------------------- host decode
  localparam logic [2:0] R_NONE = 3'd0, R_BANK = 3'd1, R_X = 3'd2, R_H = 3'd3, R_TANH = 3'd4;
  logic [2:0]     h_region;
  logic [3:0]     h_lane;
  logic [BAW-1:0] h_off;
  logic [7:0]     h_col;
  always_comb begin
    h_col = 8'(host_addr - A_B);
    h_lane = '0;
    h_off = '0;
    if (host_addr < A_B) begin
      // W: host_addr = i*192 + g*64 + j, so host_addr >> 6 = 3i + g and the bank word is q*195 + 3 + 3i + g
      h_region = R_BANK;
      h_lane = host_addr[3:0];
      h_off = group_base(host_addr[5:4]) + BAW'(3) + BAW'(host_addr[13:6]);
    end else if (host_addr < A_X) begin
      // b: column g*64 + j, bank word q*195 + g
      h_region = R_BANK;
      h_lane = h_col[3:0];
      h_off = group_base(h_col[5:4]) + BAW'(h_col[7:6]);
    end else if (host_addr < A_H) begin
      h_region = R_X;
    end else if (host_addr < A_T) begin
      h_region = R_H;
    end else if (host_addr < A_END) begin
      h_region = R_TANH;
    end else begin
      h_region = R_NONE;
    end
  end
  wire [5:0] h_idx = host_addr[5:0];  // x and h regions start at multiples of 64
  wire host_wr = host_we && !busy;

  // ---------------------------------------------------------------- controller
  logic           issuing;
  logic [BAW-1:0] c;
  logic [1:0]     g;
  logic [6:0]     k;
  logic [1:0]     q;
  logic           gate_wlast;
  always_ff @(posedge clk) begin
    if (rst) begin
      busy <= 1'b0;
      done <= 1'b0;
      issuing <= 1'b0;
    end else begin
      done <= 1'b0;
      if (!busy && start) begin
        busy <= 1'b1;
        issuing <= 1'b1;
        c <= '0;
        g <= '0;
        k <= '0;
        q <= '0;
      end else if (issuing) begin
        c <= c + 1'b1;
        if (g == 2'd2) begin
          g <= '0;
          if (k == 7'(ROWS - 1)) begin
            k <= '0;
            q <= q + 1'b1;
            if (q == 2'(GROUPS - 1)) issuing <= 1'b0;
          end else begin
            k <= k + 1'b1;
          end
        end else begin
          g <= g + 1'b1;
        end
      end
      if (gate_wlast) begin
        busy <= 1'b0;
        done <= 1'b1;
      end
    end
  end

  // stage-0 control and its pipeline to stage 3 (accumulate)
  wire first0 = (k == '0);
  wire last0 = (k == 7'(ROWS - 1)) && (g == 2'd2);
  logic       v1, v2, v3, v4, v5;
  logic [1:0] q1, q2, q3, q4, q5;
  logic       f1, f2, f3, f4, l1, l2, l3, l4, l5;
  always_ff @(posedge clk) begin
    {q1, f1, l1} <= {q, first0, last0};
    {q2, f2, l2} <= {q1, f1, l1};
    {q3, f3, l3} <= {q2, f2, l2};
    {q4, f4, l4} <= {q3, f3, l3};
    {q5, l5} <= {q4, l4};
    if (rst) {v1, v2, v3, v4, v5} <= '0;
    else {v1, v2, v3, v4, v5} <= {issuing, v1, v2, v3, v4};
  end
  wire drain_load = v5 && l5;  // stage 5: the cycle after a group's last accumulate

  // ---------------------------------------------------------------- memories
  // Weight banks: one word per lane per cycle, all at the same address while issuing.
  wire [BAW-1:0] bank_addr = issuing ? c : h_off;
  logic [15:0] bank_rdata [LANES];
  for (genvar l = 0; l < LANES; l++) begin : g_bank
    ws_ram_1rw #(.WORDS(BANK_WORDS), .AW(BAW), .DW(16)) u_bank (
        .clk, .we(host_wr && h_region == R_BANK && h_lane == 4'(l)), .addr(bank_addr), .wdata(host_wdata),
        .rdata(bank_rdata[l]));
  end

  // x buffer
  logic [15:0] x_rdata;
  ws_ram_1rw #(.WORDS(64), .AW(6), .DW(16)) u_x (
      .clk, .we(host_wr && h_region == R_X), .addr(issuing ? 6'(k - 1'b1) : h_idx), .wdata(host_wdata),
      .rdata(x_rdata));

  // broadcast input register (stage 2)
  logic [15:0] xb_q;
  always_ff @(posedge clk) xb_q <= f1 ? X_ONE : x_rdata;

  // h buffer: the gating unit reads and writes it while busy, the host otherwise
  logic [5:0]  gate_raddr, gate_waddr;
  logic        gate_we;
  logic [15:0] gate_wdata, h_rdata;
  ws_ram_1r1w #(.WORDS(64), .AW(6), .DW(16)) u_h (
      .clk, .raddr(busy ? gate_raddr : h_idx), .rdata(h_rdata),
      .we(busy ? gate_we : host_wr && h_region == R_H), .waddr(busy ? gate_waddr : h_idx),
      .wdata(busy ? gate_wdata : host_wdata));

  // ---------------------------------------------------------------- PE array and drain chain
  logic [95:0] drain [LANES + 1];
  assign drain[LANES] = '0;
  logic [4:0] dcnt;
  logic [1:0] dq;
  wire        gate_valid = (dcnt != '0);
  wire [3:0]  gate_s = 4'(5'd16 - dcnt);
  always_ff @(posedge clk) begin
    if (rst) dcnt <= '0;
    else if (drain_load) dcnt <= 5'd16;
    else if (gate_valid) dcnt <= dcnt - 1'b1;
    if (drain_load) dq <= q5;
  end

  for (genvar l = 0; l < LANES; l++) begin : g_pe
    ws_pe u_pe (
        .clk, .w(bank_rdata[l]), .xb(xb_q), .acc_first(f4), .drain_load,
        .drain_shift(gate_valid), .drain_in(drain[l + 1]), .drain_out(drain[l]));
  end

  // ---------------------------------------------------------------- gating unit
  ws_gate u_gate (
      .clk, .rst, .in_valid(gate_valid), .in_last(gate_valid && dq == 2'(GROUPS - 1) && gate_s == 4'd15),
      .in_j({dq, gate_s}), .acc_r(drain[0][31:0]), .acc_c(drain[0][63:32]), .acc_u(drain[0][95:64]),
      .h_raddr(gate_raddr), .h_rdata, .h_we(gate_we), .h_waddr(gate_waddr), .h_wdata(gate_wdata),
      .wlast(gate_wlast));

  // ---------------------------------------------------------------- host read data
  logic [2:0] rsel_q;
  logic [3:0] rlane_q;
  always_ff @(posedge clk) begin
    rsel_q <= h_region;
    rlane_q <= h_lane;
  end
  always_comb begin
    unique case (rsel_q)
      R_BANK: host_rdata = bank_rdata[rlane_q];
      R_X: host_rdata = x_rdata;
      R_H: host_rdata = h_rdata;
      default: host_rdata = '0;
    endcase
  end
endmodule
`default_nettype wire
