// Wrapper of ws_gru_block for fullstep/tb/ws_block/run_ws.py (a copy of main's tb/gru_block/gru_block_tb.sv): the clock is generated here, in
// the simulator (Verilator --timing), so cocotb wakes up only for host transfers and `done` instead
// of every clock edge. cocotb drives rst, start and the host port; their names match ws_gru_block's.
`timescale 1ns / 1ps
`default_nettype none
module ws_block_tb;
  logic                                 clk = 1'b0;
  logic                                 rst = 1'b1;
  logic [gru_params_pkg::ADDR_BITS-1:0] host_addr = '0;
  logic [15:0]                          host_wdata = '0;
  logic                                 host_we = 1'b0;
  logic [15:0]                          host_rdata;
  logic                                 start = 1'b0;
  logic                                 busy, done;

  always #5 clk = ~clk;  // 10 ns period, as test_gru_block.PERIOD_NS

  ws_gru_block dut (.clk, .rst, .host_addr, .host_wdata, .host_we, .host_rdata, .start, .busy, .done);
endmodule
`default_nettype wire
