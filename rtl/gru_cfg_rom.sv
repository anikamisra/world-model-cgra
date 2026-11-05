// Configuration memory of the GRU block (spec §6 Step 4): the bitstream of every kernel in the array's
// schedule (gru_cgra_cfg_pkg CFG, written by rtl/gen_rtl.py), read one bit at a time by the scan-chain
// loader in rtl/gru_block.sv. A read-only memory of KERNELS x CFG_BITS bits: the Step 5 synthesis
// reports its size, as for the scratchpad, instead of synthesizing it as logic.
`default_nettype none
module gru_cfg_rom (
  input  wire [gru_cgra_cfg_pkg::KERNEL_W-1:0]            kernel,
  input  wire [$clog2(gru_cgra_cfg_pkg::CFG_BITS + 1)-1:0] index,   // bit index; CFG_BITS reads 0
  output wire                                             bit_out
);
  localparam int BITS = gru_cgra_cfg_pkg::CFG_BITS;
  localparam int KERNELS = gru_cgra_cfg_pkg::KERNELS;
  localparam logic [KERNELS*BITS-1:0] CFG = gru_cgra_cfg_pkg::CFG;
  assign bit_out = 32'(index) < BITS && 32'(kernel) < KERNELS ? CFG[32'(kernel) * BITS + 32'(index)] : 1'b0;
endmodule
`default_nettype wire
