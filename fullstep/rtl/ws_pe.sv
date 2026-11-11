// Weight-stationary PE (fullstep/docs/04_ws_block.md §3).
//
// One lane of the 4x4 array. Its private weight bank sits next to it (ws_gru_block); the PE computes:
//   stage 1  w_q    <= bank word                      (the bank's registered read data, registered here)
//   stage 2  p_lo   <= w_q * xb[7:0], p_hi <= w_q * xb[15:8]   (the 16x16 product as two 16x8 halves;
//                                                               xb is the broadcast input register)
//   stage 3  prod_q <= (p_hi << 8) + p_lo
//   stage 4  ring   <= (first ? 0 : head) + prod_q   (32-bit, wraps; first = the bias row of a group)
//   stage 5  drain  <= {u, c, r} after a group's last word (from the ring registers, off the adder path)
// Splitting the multiplier and its final add over stages 2-3 keeps every stage at or below the gating
// unit's slowest one (fullstep/results/ws_synth.md).
// The three accumulators (r, c, u) form a 3-entry ring that rotates every cycle: the words arrive as
// r, c, u, r, c, u, ..., so the accumulator needed next is always at the head and no select mux or write
// decode sits in the accumulate path. A step's first three words are bias rows (first = 1), which also
// aligns the ring, so it needs no reset and may rotate while idle (a real chip would clock-gate it).
// The cycle after the last word of a group (the u row of x[63]) the ring holds the final {r, c, u}; they
// are latched into the drain register, which then shifts one lane per cycle towards lane 0 and the gating
// unit while the next group runs.
`default_nettype none
module ws_pe (
  input  wire        clk,
  input  wire [15:0] w,            // stage 1: bank read data
  input  wire [15:0] xb,           // stage 2: broadcast input (x[i], or 1.0 for the bias row)
  input  wire        acc_first,    // stage 4: load the product instead of adding (bias row)
  input  wire        drain_load,   // stage 5: the cycle after a group's last word: drain <= {u, c, r}
  input  wire        drain_shift,  // drain <= drain_in (the next lane's drain)
  input  wire [95:0] drain_in,
  output wire [95:0] drain_out     // {acc_u, acc_c, acc_r}
);
  logic signed [15:0] w_q;
  logic signed [24:0] p_lo;   // w * xb[7:0] (low byte unsigned)
  logic signed [23:0] p_hi;   // w * xb[15:8] (high byte signed)
  logic [31:0]        prod_q;
  logic [31:0] ring0, ring1, ring2;  // ring0 = head (the accumulator of the current word)
  logic [95:0] drain_q;

  always_ff @(posedge clk) begin
    w_q <= w;
    p_lo <= w_q * $signed({1'b0, xb[7:0]});
    p_hi <= w_q * $signed(xb[15:8]);
    prod_q <= {p_hi[23:0], 8'd0} + 32'($signed(p_lo));
  end

  logic [31:0] sum;
  always_comb sum = (acc_first ? 32'd0 : ring0) + prod_q;

  always_ff @(posedge clk) begin
    ring0 <= ring1;
    ring1 <= ring2;
    ring2 <= sum;
    // After a group's last word (a u row) the ring holds {ring0, ring1, ring2} = {r, c, u}, all final.
    if (drain_load) drain_q <= {ring2, ring1, ring0};
    else if (drain_shift) drain_q <= drain_in;
  end
  assign drain_out = drain_q;
endmodule
`default_nettype wire
