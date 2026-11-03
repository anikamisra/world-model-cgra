// GRU block (spec §3.4, §6 Step 4): one GRU block step per start pulse, on CGRA-ME's array of one
// architecture. Compile with rtl/gru_params_pkg.sv and one array's rtl/generated/<arch>/
// (gru_cgra_cfg_pkg.sv, gru_array.sv, cgrame.v; written by rtl/gen_rtl.py), plus gru_scratchpad.sv.
//
// Host (§3.4): word-addressed 16-bit port onto the scratchpad (W, b, x, h, tanh table); read data one
// cycle after the address. `start` is accepted while `busy` is low; `busy` stays high until `done`,
// a one-cycle pulse after the last h word is written; h is updated in place. Host accesses while
// `busy` is high are ignored (the host does not touch the buffers then).
//
// Controller: for each run of gru_cgra_cfg_pkg's run table (the array's kernel schedule, Step 3):
//   LOAD  unless the run's kernel is the configuration already in the array: shift its bitstream
//         into CGRA-ME's scan chain, one bit per cycle on a gated Config_Clock, with the array
//         held in reset (CGRA-ME's configuration interface, used as generated);
//   RUN   drive the run's IO-pin inputs, release the array and watch every memory port for the
//         store to the run's drain-marker address: CGRA-ME has no trip count, so a kernel runs on
//         into its padded iteration space, and that store marks the first padded iteration;
//   TAIL  run RUN_TAIL more cycles so the last real iteration's in-flight stores land;
//   STOP  hold the array in reset for one cycle (registers and context counters clear, the
//         configuration stays), then start the next run, or pulse `done`.
// The configuration persists across steps, so a step that starts with the kernel loaded last skips
// that load.
`default_nettype none
module gru_block #(
  parameter int B = gru_params_pkg::B
) (
  input  wire                                  clk,
  input  wire                                  rst,
  input  wire [gru_params_pkg::ADDR_BITS-1:0]  host_addr,
  input  wire [15:0]                           host_wdata,
  input  wire                                  host_we,
  output wire [15:0]                           host_rdata,
  input  wire                                  start,
  output logic                                 busy,
  output logic                                 done
);
  import gru_cgra_cfg_pkg::*;

  // The kernels, memory map and configurations are generated for one block size.
  if (B != gru_params_pkg::B) begin : g_block_size
    $error("gru_block: B = %0d, but the kernels were generated for B = %0d", B, gru_params_pkg::B);
  end

  localparam int RUN_W = RUNS > 1 ? $clog2(RUNS) : 1;
  localparam int BIT_W = $clog2(CFG_BITS + 1);
  localparam logic [RUN_W-1:0] LAST_RUN = RUN_W'(RUNS - 1);
  localparam logic [BIT_W-1:0] LAST_BIT = BIT_W'(CFG_BITS);

  typedef enum logic [2:0] {S_IDLE, S_LOAD, S_RUN, S_TAIL, S_STOP} state_t;
  state_t state;

  logic [RUN_W-1:0]    run;          // current run of the table
  logic [KERNEL_W-1:0] loaded;       // kernel whose configuration is (being) shifted in
  logic                loaded_ok;    // `loaded` is complete in the array
  logic [BIT_W-1:0]    bit_i;        // next configuration bit to present on ConfigIn
  logic [15:0]         tail;
  logic                cgra_reset, cgra_enable;
  logic                cfg_bit, cfg_shift, cfg_shift_n, cfg_clk;

  // Array and scratchpad.
  logic [MEM_PORTS-1:0][31:0] mem_addr, mem_wdata, mem_rdata;
  logic [MEM_PORTS-1:0]       mem_wreq;
  logic [IO_PINS-1:0][31:0]   io_in;
  /* verilator lint_off UNUSEDSIGNAL */
  logic [IO_PINS-1:0][31:0]   io_out;    // IO pins are inputs only in every mapping
  logic                       cfg_out;   // end of the scan chain
  /* verilator lint_on UNUSEDSIGNAL */

  assign io_in = RUN_IO[run];

  gru_array cgra (
    .clk(clk), .cgra_reset(cgra_reset), .cgra_enable(cgra_enable),
    .cfg_clk(cfg_clk), .cfg_reset(rst), .cfg_in(cfg_bit), .cfg_out(cfg_out),
    .mem_addr(mem_addr), .mem_wdata(mem_wdata), .mem_wreq(mem_wreq), .mem_rdata(mem_rdata),
    .io_in(io_in), .io_out(io_out)
  );

  gru_scratchpad #(.PORTS(MEM_PORTS)) scratchpad (
    .clk(clk), .cgra_en(cgra_enable & ~cgra_reset),
    .addr(mem_addr), .wdata(mem_wdata), .wreq(mem_wreq), .rdata(mem_rdata),
    .host_addr(host_addr), .host_we(host_we & ~busy), .host_wdata(host_wdata), .host_rdata(host_rdata)
  );

  // Gated configuration clock: the enable changes only while clk is low, so cfg_clk has no glitch.
  always_ff @(negedge clk) cfg_shift_n <= cfg_shift;
  assign cfg_clk = clk & cfg_shift_n;

  logic drain_hit;
  always_comb begin
    drain_hit = 1'b0;
    for (int p = 0; p < MEM_PORTS; p++)
      if (mem_wreq[p] && mem_addr[p] == RUN_DRAIN[run]) drain_hit = 1'b1;
  end

  // First state of run r: LOAD, unless its kernel's configuration is already in the array.
  logic [RUN_W-1:0]    next_run;
  logic [KERNEL_W-1:0] next_kernel;
  logic                next_loaded;
  assign next_run    = (state == S_IDLE) ? '0 : run + 1'b1;
  assign next_kernel = RUN_KERNEL[next_run];
  assign next_loaded = loaded_ok && loaded == next_kernel;

  always_ff @(posedge clk) begin
    done <= 1'b0;
    if (rst) begin
      state <= S_IDLE;
      busy <= 1'b0;
      run <= '0;
      loaded <= '0;
      loaded_ok <= 1'b0;
      bit_i <= '0;
      tail <= '0;
      cgra_reset <= 1'b1;
      cgra_enable <= 1'b0;
      cfg_bit <= 1'b0;
      cfg_shift <= 1'b0;
    end else begin
      // Entering a run (from IDLE on start, or from STOP): load or release.
      if ((state == S_IDLE && start) || (state == S_STOP && run != LAST_RUN)) begin
        busy <= 1'b1;
        run <= next_run;
        if (next_loaded) begin
          state <= S_RUN;
          cgra_reset <= 1'b0;
          cgra_enable <= 1'b1;
        end else begin
          // ConfigIn holds bit 0 before the first gated edge; that edge and the next CFG_BITS - 1
          // capture bits 0 .. CFG_BITS - 1.
          state <= S_LOAD;
          loaded <= next_kernel;
          loaded_ok <= 1'b0;
          cfg_bit <= CFG[next_kernel][0];
          bit_i <= BIT_W'(1);
          cfg_shift <= 1'b1;
        end
      end else begin
        unique case (state)
          S_LOAD: begin
            if (bit_i == LAST_BIT) begin  // this edge captures the last bit
              cfg_shift <= 1'b0;
              loaded_ok <= 1'b1;
              state <= S_RUN;
              cgra_reset <= 1'b0;
              cgra_enable <= 1'b1;
            end else begin
              cfg_bit <= CFG[loaded][bit_i];
              bit_i <= bit_i + 1'b1;
            end
          end
          S_RUN: begin
            if (drain_hit) begin
              state <= S_TAIL;
              tail <= RUN_TAIL[run];
            end
          end
          S_TAIL: begin
            if (tail == '0) begin
              state <= S_STOP;
              cgra_enable <= 1'b0;
              cgra_reset <= 1'b1;
            end else begin
              tail <= tail - 1'b1;
            end
          end
          S_STOP: begin  // last run done (other runs restart above)
            state <= S_IDLE;
            busy <= 1'b0;
            done <= 1'b1;
          end
          default: ;  // S_IDLE without start
        endcase
      end
    end
  end
endmodule
`default_nettype wire
