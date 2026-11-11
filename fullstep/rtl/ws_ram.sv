// SRAM models of the weight-stationary GRU block (fullstep/docs/04_ws_block.md). Behavioral, for
// simulation; synthesis (fullstep/eval/ws_synth.py) keeps them as black boxes and reports their bits,
// as main's flow does for its scratchpad (eval/synth.py).
`default_nettype none
/* verilator lint_off DECLFILENAME */

// One read/write port; the read data is registered (valid the cycle after the address). A write returns
// the old word.
module ws_ram_1rw #(
  parameter int WORDS = 780,
  parameter int AW = 10,
  parameter int DW = 16
) (
  input  wire          clk,
  input  wire          we,
  input  wire [AW-1:0] addr,
  input  wire [DW-1:0] wdata,
  output logic [DW-1:0] rdata
);
  logic [DW-1:0] mem [WORDS];
  always_ff @(posedge clk) begin
    if (we) mem[addr] <= wdata;
    rdata <= mem[addr];
  end
endmodule

// One read port (registered read data) and one write port.
module ws_ram_1r1w #(
  parameter int WORDS = 64,
  parameter int AW = 6,
  parameter int DW = 16
) (
  input  wire          clk,
  input  wire [AW-1:0] raddr,
  output logic [DW-1:0] rdata,
  input  wire          we,
  input  wire [AW-1:0] waddr,
  input  wire [DW-1:0] wdata
);
  logic [DW-1:0] mem [WORDS];
  always_ff @(posedge clk) begin
    if (we) mem[waddr] <= wdata;
    rdata <= mem[raddr];
  end
endmodule
/* verilator lint_on DECLFILENAME */
`default_nettype wire
