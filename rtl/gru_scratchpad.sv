// Scratchpad of the GRU block (spec §3.4, §6 Step 4): the CGRA-side memory map of the Step 3
// kernels (params/gru_params.yaml cgra_memory, byte addresses) behind every memory port of the
// array, plus the host port with the §3.4 word map.
//
// CGRA-ME memory ports carry an address, write data and a write request but no access width, so
// the width is a property of the region (as in tb/cgra_kernel/cgra_ram.sv, Step 3):
//   [CGRA_SUM, CGRA_SUM + CGRA_SUM_BYTES)  32-bit words (the running sums);
//   everything else                        16-bit values: reads sign-extend, writes store the low half.
// Storage is 16-bit words over [CGRA_MEM_LO, CGRA_MEM_BYTES), every region with its pads; a 32-bit
// access uses two adjacent words. Addresses outside that range read 0 and drop writes.
// Reads are synchronous: data the cycle after the address, as CGRA-ME expects; every port reads every
// cycle. Writes are accepted only while `cgra_en` is high: the memory ports' write requests are
// configuration bits, so they toggle while a bitstream shifts in. Writes from several ports in one
// cycle apply in port order.
// Host port: a word address of the §3.4 map (W, b, x, h, tanh bases, tanh slopes) is the CGRA byte
// address of the same value; read data one cycle after the address.
// Port p's address, write data and read data are bits [p*32 +: 32] of addr, wdata and rdata (flat
// vectors: the RTL stays within the SystemVerilog subset Yosys 0.33 reads, for the Step 5 synthesis).
`default_nettype none
module gru_scratchpad #(
  parameter int PORTS = 4
) (
  input  wire                                  clk,
  input  wire                                  cgra_en,
  input  wire [PORTS*32-1:0]                   addr,
  input  wire [PORTS*32-1:0]                   wdata,
  input  wire [PORTS-1:0]                      wreq,
  output logic [PORTS*32-1:0]                  rdata,
  input  wire [gru_params_pkg::ADDR_BITS-1:0]  host_addr,
  input  wire                                  host_we,
  input  wire [15:0]                           host_wdata,
  output logic [15:0]                          host_rdata
);
  // Memory maps (rtl/gru_params_pkg.sv).
  localparam int ADDR_BITS = gru_params_pkg::ADDR_BITS;
  localparam logic [31:0] ADDR_W = 32'(gru_params_pkg::ADDR_W);
  localparam logic [31:0] ADDR_B = 32'(gru_params_pkg::ADDR_B);
  localparam logic [31:0] ADDR_X = 32'(gru_params_pkg::ADDR_X);
  localparam logic [31:0] ADDR_H = 32'(gru_params_pkg::ADDR_H);
  localparam logic [31:0] ADDR_TANH = 32'(gru_params_pkg::ADDR_TANH);
  localparam logic [31:0] ADDR_SLOPE = 32'(gru_params_pkg::ADDR_TANH + gru_params_pkg::TANH_SEGMENTS);
  localparam logic [31:0] ADDR_WORDS = 32'(gru_params_pkg::ADDR_WORDS);
  localparam logic [31:0] CGRA_W = 32'(gru_params_pkg::CGRA_W);
  localparam logic [31:0] CGRA_BIAS = 32'(gru_params_pkg::CGRA_BIAS);
  localparam logic [31:0] CGRA_X = 32'(gru_params_pkg::CGRA_X);
  localparam logic [31:0] CGRA_H = 32'(gru_params_pkg::CGRA_H);
  localparam logic [31:0] CGRA_TBASE = 32'(gru_params_pkg::CGRA_TBASE);
  localparam logic [31:0] CGRA_TSLOPE = 32'(gru_params_pkg::CGRA_TSLOPE);
  localparam logic [31:0] LO = 32'(gru_params_pkg::CGRA_MEM_LO);
  localparam logic [31:0] HI = 32'(gru_params_pkg::CGRA_MEM_BYTES);
  localparam logic [31:0] SUM_LO = 32'(gru_params_pkg::CGRA_SUM);
  localparam logic [31:0] SUM_HI = 32'(gru_params_pkg::CGRA_SUM + gru_params_pkg::CGRA_SUM_BYTES);
  localparam int WORDS = (gru_params_pkg::CGRA_MEM_BYTES - gru_params_pkg::CGRA_MEM_LO) / 2;
  localparam int IW = $clog2(WORDS);

  logic [15:0] mem [WORDS];

  function automatic logic in_range(input logic [31:0] a);
    in_range = a >= LO && a < HI;
  endfunction

  function automatic logic [IW-1:0] index(input logic [31:0] a);
    index = IW'((a - LO) >> 1);
  endfunction

  function automatic logic is32(input logic [31:0] a);
    is32 = a >= SUM_LO && a < SUM_HI;
  endfunction

  // Host word address -> CGRA byte address of the same value.
  function automatic logic [31:0] host_byte(input logic [ADDR_BITS-1:0] a);
    logic [31:0] w;
    w = 32'(a);
    if (w < ADDR_B)          host_byte = CGRA_W + 2 * (w - ADDR_W);
    else if (w < ADDR_X)     host_byte = CGRA_BIAS + 2 * (w - ADDR_B);
    else if (w < ADDR_H)     host_byte = CGRA_X + 2 * (w - ADDR_X);
    else if (w < ADDR_TANH)  host_byte = CGRA_H + 2 * (w - ADDR_H);
    else if (w < ADDR_SLOPE) host_byte = CGRA_TBASE + 2 * (w - ADDR_TANH);
    else                     host_byte = CGRA_TSLOPE + 2 * (w - ADDR_SLOPE);
  endfunction

  logic          host_ok;
  logic [IW-1:0] host_index;
  assign host_ok = 32'(host_addr) < ADDR_WORDS;
  assign host_index = index(host_byte(host_addr));

  always_ff @(posedge clk) begin
    for (int p = 0; p < PORTS; p++) begin
      if (!in_range(addr[p*32 +: 32]))   rdata[p*32 +: 32] <= '0;
      else if (is32(addr[p*32 +: 32]))   rdata[p*32 +: 32] <= {mem[index(addr[p*32 +: 32]) + IW'(1)],
                                                              mem[index(addr[p*32 +: 32])]};
      else                               rdata[p*32 +: 32] <= {{16{mem[index(addr[p*32 +: 32])][15]}},
                                                              mem[index(addr[p*32 +: 32])]};
    end
    for (int p = 0; p < PORTS; p++) begin
      if (cgra_en && wreq[p] && in_range(addr[p*32 +: 32])) begin
        mem[index(addr[p*32 +: 32])] <= wdata[p*32 +: 16];
        if (is32(addr[p*32 +: 32])) mem[index(addr[p*32 +: 32]) + IW'(1)] <= wdata[p*32 + 16 +: 16];
      end
    end
    host_rdata <= host_ok ? mem[host_index] : '0;
    if (host_we && host_ok) mem[host_index] <= host_wdata;
  end
endmodule
`default_nettype wire
