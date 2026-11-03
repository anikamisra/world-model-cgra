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
`default_nettype none
module gru_scratchpad #(
  parameter int PORTS = 4
) (
  input  wire                                  clk,
  input  wire                                  cgra_en,
  input  wire [PORTS-1:0][31:0]                addr,
  input  wire [PORTS-1:0][31:0]                wdata,
  input  wire [PORTS-1:0]                      wreq,
  output logic [PORTS-1:0][31:0]               rdata,
  input  wire [gru_params_pkg::ADDR_BITS-1:0]  host_addr,
  input  wire                                  host_we,
  input  wire [15:0]                           host_wdata,
  output logic [15:0]                          host_rdata
);
  import gru_params_pkg::*;

  localparam int WORDS = (CGRA_MEM_BYTES - CGRA_MEM_LO) / 2;
  localparam int IW = $clog2(WORDS);
  localparam logic [31:0] LO = 32'(CGRA_MEM_LO);
  localparam logic [31:0] HI = 32'(CGRA_MEM_BYTES);
  localparam logic [31:0] SUM_LO = 32'(CGRA_SUM);
  localparam logic [31:0] SUM_HI = 32'(CGRA_SUM + CGRA_SUM_BYTES);

  logic [15:0] mem [WORDS];

  function automatic logic in_range(input logic [31:0] a);
    return a >= LO && a < HI;
  endfunction

  function automatic logic [IW-1:0] index(input logic [31:0] a);
    return IW'((a - LO) >> 1);
  endfunction

  function automatic logic is32(input logic [31:0] a);
    return a >= SUM_LO && a < SUM_HI;
  endfunction

  // Host word address -> CGRA byte address of the same value.
  function automatic logic [31:0] host_byte(input logic [ADDR_BITS-1:0] a);
    logic [31:0] w;
    w = 32'(a);
    if (w < 32'(ADDR_B))                        return 32'(CGRA_W) + 2 * (w - 32'(ADDR_W));
    else if (w < 32'(ADDR_X))                   return 32'(CGRA_BIAS) + 2 * (w - 32'(ADDR_B));
    else if (w < 32'(ADDR_H))                   return 32'(CGRA_X) + 2 * (w - 32'(ADDR_X));
    else if (w < 32'(ADDR_TANH))                return 32'(CGRA_H) + 2 * (w - 32'(ADDR_H));
    else if (w < 32'(ADDR_TANH + TANH_SEGMENTS)) return 32'(CGRA_TBASE) + 2 * (w - 32'(ADDR_TANH));
    else                                        return 32'(CGRA_TSLOPE) + 2 * (w - 32'(ADDR_TANH + TANH_SEGMENTS));
  endfunction

  logic          host_ok;
  logic [IW-1:0] host_index;
  assign host_ok = 32'(host_addr) < 32'(ADDR_WORDS);
  assign host_index = index(host_byte(host_addr));

  always_ff @(posedge clk) begin
    for (int p = 0; p < PORTS; p++) begin
      if (!in_range(addr[p]))   rdata[p] <= '0;
      else if (is32(addr[p]))   rdata[p] <= {mem[index(addr[p]) + IW'(1)], mem[index(addr[p])]};
      else                      rdata[p] <= {{16{mem[index(addr[p])][15]}}, mem[index(addr[p])]};
    end
    for (int p = 0; p < PORTS; p++) begin
      if (cgra_en && wreq[p] && in_range(addr[p])) begin
        mem[index(addr[p])] <= wdata[p][15:0];
        if (is32(addr[p])) mem[index(addr[p]) + IW'(1)] <= wdata[p][31:16];
      end
    end
    host_rdata <= host_ok ? mem[host_index] : '0;
    if (host_we && host_ok) mem[host_index] <= host_wdata;
  end
endmodule
`default_nettype wire
