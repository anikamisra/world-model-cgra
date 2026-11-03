// Byte-addressed memory behind the CGRA-ME memory ports, for the Step 3 kernel testbenches.
//
// CGRA-ME memory ports carry an address, write data and a write request, but no access width, so
// the width is a property of the region (params/gru_params.yaml, cgra_memory):
//   [SUM_LO, SUM_HI)  32-bit little-endian words (the running sums);
//   everything else   16-bit values: reads return them sign-extended, writes store the low half.
// Reads are synchronous: data appears the cycle after the address (as CGRA-ME expects). A port
// reads every cycle; writes from several ports in one cycle are applied in port order.
// The memory is initialised from INIT_HEX (one byte per line) and written to DUMP_HEX when `dump`
// rises. `stop_seen` latches when any port writes STOP_ADDR (the first drain store).
// Writes are accepted only while `en` is high (the array enabled and out of reset): the memory
// ports' write requests are configuration bits, so they toggle while the bitstream shifts through
// the scan chain, and those stray writes would corrupt memory. A memory system around a CGRA-ME
// array must gate them the same way (Step 4).
`default_nettype none
module cgra_ram #(
  parameter int PORTS = 4,
  parameter int BYTES = 1 << 17,
  parameter logic [31:0] SUM_LO = 32'h0,
  parameter logic [31:0] SUM_HI = 32'h0
) (
  input  wire                    clk,
  input  wire                    en,
  input  wire [PORTS-1:0][31:0]  addr,
  input  wire [PORTS-1:0][31:0]  wdata,
  input  wire [PORTS-1:0]        wreq,
  output reg  [PORTS-1:0][31:0]  rdata,
  input  wire [31:0]             stop_addr,
  output reg                     stop_seen,
  input  wire                    dump
);
  localparam int AW = $clog2(BYTES);
  reg [7:0] mem [0:BYTES-1];
  string init_hex, dump_hex;
  initial begin
    stop_seen = 1'b0;
    if (!$value$plusargs("INIT_HEX=%s", init_hex)) init_hex = "ram_init.hex";
    if (!$value$plusargs("DUMP_HEX=%s", dump_hex)) dump_hex = "ram_dump.hex";
    $readmemh(init_hex, mem);
  end

  function automatic logic is32(input logic [31:0] a);
    return a >= SUM_LO && a < SUM_HI;
  endfunction

  always @(posedge clk) begin
    for (int p = 0; p < PORTS; p++) begin
      logic [AW-1:0] a;
      a = addr[p][AW-1:0];
      if (is32(addr[p])) rdata[p] <= {mem[a + 3], mem[a + 2], mem[a + 1], mem[a]};
      else               rdata[p] <= {{16{mem[a + 1][7]}}, mem[a + 1], mem[a]};
    end
    for (int p = 0; p < PORTS; p++) begin
      if (en && wreq[p]) begin
        logic [AW-1:0] a;
        a = addr[p][AW-1:0];
        mem[a] <= wdata[p][7:0];
        mem[a + 1] <= wdata[p][15:8];
        if (is32(addr[p])) begin
          mem[a + 2] <= wdata[p][23:16];
          mem[a + 3] <= wdata[p][31:24];
        end
        if (addr[p] == stop_addr) stop_seen <= 1'b1;
      end
    end
  end

  always @(posedge dump) $writememh(dump_hex, mem);

  // Optional trace for debugging (+TRACE_LO=<cycle> +TRACE_HI=<cycle>): every port, every cycle.
  int unsigned cycle = 0, trace_lo = 0, trace_hi = 0;
  initial begin
    if (!$value$plusargs("TRACE_LO=%d", trace_lo)) trace_lo = 0;
    if (!$value$plusargs("TRACE_HI=%d", trace_hi)) trace_hi = 0;
  end
  always @(posedge clk) begin
    cycle <= cycle + 1;
    if (cycle >= trace_lo && cycle < trace_hi)
      for (int p = 0; p < PORTS; p++)
        $display("T %0d p%0d a=%h w=%0d wd=%h rd=%h", cycle, p, addr[p], wreq[p], wdata[p], rdata[p]);
  end
endmodule
`default_nettype wire
