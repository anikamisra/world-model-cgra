// Step 0 smoke harness: the CGRA-ME-generated ADRES 4x4 array (cgra_U0), the bitstream
// configurator CGRA-ME generates with --gen-testbench (CGRA_configurator), and a word-addressed
// RAM behind the array's four memory ports. CGRA-ME emits no RAM model or checker; cocotb
// (test_cgrame_smoke.py) drives this top level and checks the output pin.
`default_nettype none
module smoke_top #(
  parameter int RAM_WORDS = 1024
) (
  input  wire        clk,
  input  wire        cfg_reset,     // clears the configurator and the scan chain
  input  wire        cfg_enable,    // shift the bitstream while high (until cfg_done)
  output wire        cfg_done,
  input  wire        cgra_reset,
  input  wire        cgra_enable,
  output wire [31:0] io_out0,
  output wire [31:0] io_out1,
  output wire [31:0] io_out2,
  output wire [31:0] io_out3
);
  // ---- configuration: one bit per clock from CGRA_configurator into the scan chain ----
  wire cfg_bit;
  CGRA_configurator configurator (
    .clock(clk), .enable(cfg_enable), .sync_reset(cfg_reset),
    .bitstream(cfg_bit), .done(cfg_done));

  // The configurator updates `bitstream` on the same edge the chain samples it, so the chain
  // must see exactly TOTAL_NUM_BITS+1 edges: the first one shifts in a junk bit that the
  // remaining TOTAL_NUM_BITS edges push out of the far end. The gate opens one cycle after
  // cfg_enable rises and closes on the edge where `done` rises.
  reg cfg_shift = 1'b0;
  always @(negedge clk) cfg_shift <= cfg_enable & ~cfg_done & ~cfg_reset;
  wire config_clock = clk & cfg_shift;

  // ---- RAM behind the memory ports: byte addresses, 32-bit words, synchronous read ----
  reg [31:0] ram [0:RAM_WORDS-1];
  initial $readmemh("ram_init.hex", ram);

  wire [31:0] addr [0:3];
  wire [31:0] wdata [0:3];
  wire        wreq [0:3];
  reg  [31:0] rdata [0:3];
  genvar p;
  // Writes only while the array runs (spec §10 change 14): the memory ports' write requests are
  // configuration bits, so they toggle while the bitstream shifts in, and those stray writes would
  // corrupt a[] and b[] (they did for ILPMapper at II 2).
  generate for (p = 0; p < 4; p++) begin : g_port
    wire [31:0] word = addr[p] >> 2;
    always @(posedge clk) begin
      if (wreq[p] && cgra_enable && !cgra_reset) ram[word[$clog2(RAM_WORDS)-1:0]] <= wdata[p];
      rdata[p] <= ram[word[$clog2(RAM_WORDS)-1:0]];
    end
  end endgenerate

  cgra_U0 cgra (
    .CGRA_Clock(clk), .CGRA_Enable(cgra_enable), .CGRA_Reset(cgra_reset),
    .ConfigIn(cfg_bit), .ConfigOut(), .Config_Clock(config_clock), .Config_Reset(cfg_reset),
    .io_top_0_IOPin_bidir_in(32'd0), .io_top_0_IOPin_bidir_out(io_out0),
    .io_top_1_IOPin_bidir_in(32'd0), .io_top_1_IOPin_bidir_out(io_out1),
    .io_top_2_IOPin_bidir_in(32'd0), .io_top_2_IOPin_bidir_out(io_out2),
    .io_top_3_IOPin_bidir_in(32'd0), .io_top_3_IOPin_bidir_out(io_out3),
    .mem_0_mem_unit_addr_to_ram(addr[0]), .mem_0_mem_unit_data_in_to_ram(wdata[0]),
    .mem_0_mem_unit_data_out_from_ram(rdata[0]), .mem_0_mem_unit_w_rq_to_ram(wreq[0]),
    .mem_1_mem_unit_addr_to_ram(addr[1]), .mem_1_mem_unit_data_in_to_ram(wdata[1]),
    .mem_1_mem_unit_data_out_from_ram(rdata[1]), .mem_1_mem_unit_w_rq_to_ram(wreq[1]),
    .mem_2_mem_unit_addr_to_ram(addr[2]), .mem_2_mem_unit_data_in_to_ram(wdata[2]),
    .mem_2_mem_unit_data_out_from_ram(rdata[2]), .mem_2_mem_unit_w_rq_to_ram(wreq[2]),
    .mem_3_mem_unit_addr_to_ram(addr[3]), .mem_3_mem_unit_data_in_to_ram(wdata[3]),
    .mem_3_mem_unit_data_out_from_ram(rdata[3]), .mem_3_mem_unit_w_rq_to_ram(wreq[3]));
endmodule
`default_nettype wire
