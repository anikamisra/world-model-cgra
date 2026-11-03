/*
 * world-model-cgra: the GRU-specialized CGRA (Step 3, docs/RSSM_team_plan.md §6 Step 3).
 * Copied into CGRA-ME's src/archs/ by scripts/setup_cgrame.sh; registered as "gru" by
 * cgra/cgra-me.patch. Derived from CGRA-ME's HyCUBE generator (src/archs/HyCUBE.cpp,
 * src/modules/HyCUBEPE.cpp) with the workload-driven changes of the spec:
 *
 *   - fused multiply-accumulate PEs ("MAC PEs", the first mac_cols columns, next to the left
 *     memory ports): a multiplier on the PE's two operand registers feeds the ALU's A input
 *     combinationally, and a third operand register feeds its B input, so one PE computes
 *     s + x*w per cycle (the running sums of gru_mac);
 *   - activation PEs (the last act_cols columns, next to the right memory ports): next to the ALU,
 *     an activation unit implements act16 (piecewise-linear tanh / sigmoid with the 128-segment
 *     table as a ROM inside the unit) and rsat16 (round, shift, saturate), cgra/ops/gen_ops.py. It
 *     shares the operand registers and has its own result register;
 *   - memory ports on both sides of every row (local storage bandwidth for W_k, h_k and the
 *     running sums), each fed by the PEs of its edge column, as in HyCUBE;
 *   - HyCUBE's reconfigurable crossbar interconnect, kept.
 * Everything is built from CGRA-ME's own modules (FuncUnit, Crossbar, Register, Multiplexer,
 * ConstUnit, MemPort, IO), so the mapping model, bitstream and Verilog come from CGRA-ME.
 * Two CGRA-ME constraints shape the PEs: a FuncUnit needs at least two modes for CGRA-ME's Verilog
 * generator (CoreIR reports an unconnected port otherwise), so the multiplier is {MUL, ADD}; and
 * ClusteredMapper groups PE locations by their number of function and routing nodes, so every PE
 * type must differ in structure (the extra units do that), not only in its op list.
 */
#include <CGRA/Exception.h>
#include <CGRA/user-inc/UserArchs.h>
#include <CGRA/user-inc/UserModules.h>

#include <cmath>
#include <string>
#include <vector>

namespace {

const char* const kDirName[4] = {"N", "E", "S", "W"};

class GruPE : public Module {
 public:
  GruPE(std::string name, Location loc, std::vector<int> dirs, bool mac, bool act, int II)
      : Module(name, loc, 32), dirs_(std::move(dirs)), mac_(mac), act_(act) {
    const int size = 32;
    const std::vector<OpGraphOpCode> alu_ops = {OpCode::ADD, OpCode::SUB, OpCode::MUL, OpCode::AND, OpCode::OR,
                                                OpCode::XOR, OpCode::SHL, OpCode::ASHR, OpCode::LSHR, OpCode::ICMP};
    const int n = static_cast<int>(dirs_.size());
    const int xbar_in = n + 3 + (mac_ ? 1 : 0) + (act_ ? 2 : 0);  // inputs + ALU, RES, const (+ MUL) (+ ACT, RESA)
    const int xbar_out = n + 2 + (mac_ ? 1 : 0);  // outputs + rega, regb (+ regc)

    addSubModule(new FuncUnit("ALU", loc, alu_ops, size, 1, 0), 0, 0.75, 0.5, 0.25);
    addSubModule(new Crossbar("crossbar", loc, xbar_in, xbar_out, size, false, II), 0.5, 0.375, 0.4, 0.4);
    addSubModule(new Register("RES", loc, size), 0.5, 0.875, 0.5, 0.125);
    addSubModule(new Register("rega", loc, size), 0, 0.05, 0.5, 0.125);
    addSubModule(new Register("regb", loc, size), 0.5, 0.05, 0.5, 0.125);
    addSubModule(new ConstUnit("const_val", loc, size, II), 0.0, 0.15, 1, 0.125);
    for (int d : dirs_) {
      addSubModule(new Register(reg(d), loc, size), 0.1 * d, 0.5, 0.1, 0.125);
      addSubModule(new Multiplexer(mux(d), loc, 2, size), 0.1 * d, 0.625, 0.1, 0.125);
      addPort(in(d), PORT_INPUT, size);
      addPort(out(d), PORT_OUTPUT, size);
    }
    if (mac_) {
      addSubModule(new FuncUnit("MUL", loc, {OpCode::MUL, OpCode::ADD}, size, 1, 0), 0.5, 0.75, 0.5, 0.25);
      addSubModule(new Register("regc", loc, size), 0.25, 0.05, 0.25, 0.125);
      addSubModule(new Multiplexer("mux_alu_a", loc, 2, size), 0, 0.3, 0.25, 0.1);
      addSubModule(new Multiplexer("mux_alu_b", loc, 2, size), 0.25, 0.3, 0.25, 0.1);
    }
    if (act_) {
      addSubModule(new FuncUnit("ACT", loc, {OpCode::ACT16, OpCode::RSAT16}, size, 1, 0), 0.5, 0.6, 0.5, 0.15);
      addSubModule(new Register("RESA", loc, size), 0.5, 0.95, 0.5, 0.05);
    }
    if (II > 1) addPort("Context", PORT_INPUT, static_cast<int>(std::ceil(std::log2(II))));

    // Configuration cells (one word per context).
    std::vector<std::string> cfgs = {"ALUconfig", "RegAConfig", "RegBConfig", "RESConfig"};
    addConfig(new ConfigCell("ALUconfig", II), {"ALU.select"});
    addConfig(new ConfigCell("RegAConfig", II), {"rega.enable"});
    addConfig(new ConfigCell("RegBConfig", II), {"regb.enable"});
    addConfig(new ConfigCell("RESConfig", II), {"RES.enable"});
    for (int d : dirs_) {
      addConfig(new ConfigCell(reg(d) + "config", II), {reg(d) + ".enable"});
      addConfig(new ConfigCell(mux(d) + "config", II), {mux(d) + ".select"});
      cfgs.push_back(reg(d) + "config");
      cfgs.push_back(mux(d) + "config");
    }
    if (mac_) {
      addConfig(new ConfigCell("RegCConfig", II), {"regc.enable"});
      addConfig(new ConfigCell("MuxAluAConfig", II), {"mux_alu_a.select"});
      addConfig(new ConfigCell("MuxAluBConfig", II), {"mux_alu_b.select"});
      cfgs.insert(cfgs.end(), {"RegCConfig", "MuxAluAConfig", "MuxAluBConfig", "MULconfig"});
      addConfig(new ConfigCell("MULconfig", II), {"MUL.select"});
    }
    if (act_) {
      addConfig(new ConfigCell("ACTconfig", II), {"ACT.select"});
      addConfig(new ConfigCell("RESAConfig", II), {"RESA.enable"});
      cfgs.insert(cfgs.end(), {"ACTconfig", "RESAConfig"});
    }
    if (II > 1) {
      for (const auto& c : cfgs) addConnection("this.Context", c + ".Context", false);
      addConnection("this.Context", "crossbar.Context", false);
      addConnection("this.Context", "const_val.Context", false);
    }

    // Inputs: optionally registered (2:1 mux), then into the crossbar.
    int k = 0;
    for (int d : dirs_) {
      addConnection("this." + in(d), reg(d) + ".in");
      addConnection("this." + in(d), mux(d) + ".in0");
      addConnection(reg(d) + ".out", mux(d) + ".in1");
      addConnection(mux(d) + ".out", "crossbar.in" + std::to_string(k++));
    }
    addConnection("ALU.out", "crossbar.in" + std::to_string(n));
    addConnection("RES.out", "crossbar.in" + std::to_string(n + 1));
    addConnection("const_val.out", "crossbar.in" + std::to_string(n + 2));
    k = 0;
    for (int d : dirs_) addConnection("crossbar.out" + std::to_string(k++), "this." + out(d));
    addConnection("crossbar.out" + std::to_string(n), "rega.in");
    addConnection("crossbar.out" + std::to_string(n + 1), "regb.in");
    if (mac_) {
      // MAC: ALU.a = rega or rega*regb, ALU.b = regb or regc.
      addConnection("crossbar.out" + std::to_string(n + 2), "regc.in");
      addConnection("MUL.out", "crossbar.in" + std::to_string(n + 3));
      addConnection("rega.out", "MUL.in_a");
      addConnection("regb.out", "MUL.in_b");
      addConnection("rega.out", "mux_alu_a.in0");
      addConnection("MUL.out", "mux_alu_a.in1");
      addConnection("regb.out", "mux_alu_b.in0");
      addConnection("regc.out", "mux_alu_b.in1");
      addConnection("mux_alu_a.out", "ALU.in_a");
      addConnection("mux_alu_b.out", "ALU.in_b");
    } else {
      addConnection("rega.out", "ALU.in_a");
      addConnection("regb.out", "ALU.in_b");
    }
    addConnection("ALU.out", "RES.in");
    if (act_) {
      // Activation unit: same operands as the ALU (rega, regb), its own result register.
      const int base = n + 3 + (mac_ ? 1 : 0);
      addConnection("rega.out", "ACT.in_a");
      addConnection("regb.out", "ACT.in_b");
      addConnection("ACT.out", "RESA.in");
      addConnection("ACT.out", "crossbar.in" + std::to_string(base));
      addConnection("RESA.out", "crossbar.in" + std::to_string(base + 1));
    }
  }

  std::string GenericName() override {
    std::string s = "gru_pe";
    for (int d : dirs_) s += kDirName[d];
    if (mac_) s += "_mac";
    if (act_) s += "_act";
    return s;
  }
  virtual ~GruPE() {}

 private:
  static std::string in(int d) { return std::string("in") + kDirName[d]; }
  static std::string out(int d) { return std::string("out") + kDirName[d]; }
  static std::string reg(int d) { return std::string("reg") + kDirName[d]; }
  static std::string mux(int d) { return std::string("mux_") + kDirName[d]; }
  std::vector<int> dirs_;
  bool mac_, act_;
};

void addContextCounter(Module* top, const std::string& target, int II) {
  if (II <= 1) return;
  const std::string cc = "context_counter_" + target;
  top->addSubModule(new ContextCounter(cc, II));
  top->addConnection("context_cell.Context_Used", cc + ".Context_Used", false);
  top->addConnection(cc + ".Context", target + ".Context", false);
}

}  // namespace

std::unique_ptr<CGRA> UserArchs::createGruArch(const ConfigStore& args) {
  const int cols = args.getInt("cols");
  const int rows = args.getInt("rows");
  const int II = args.getInt("II");
  const int mac_cols = args.getInt("mac_cols");
  const int act_cols = args.getInt("act_cols");
  if (rows < 2 || cols < 2) throw cgrame_error("gru arch needs rows, cols >= 2");
  if (mac_cols > cols || act_cols > cols) throw cgrame_error("gru arch: mac_cols and act_cols must be <= cols");
  // The MAC columns (left) and activation columns (right) may overlap: mac_cols = act_cols = cols
  // gives a homogeneous array where every PE has both units.
  const int SIZE = 32;
  enum { N = 0, E = 1, S = 2, W = 3 };

  auto cgra_storage = std::make_unique<CGRA>();
  Module* top = &cgra_storage->getTopLevelModule();
  const double mw = 1.0 / (cols + 2), mh = 1.0 / (rows + 2);
  if (II > 1) top->addSubModule(new ContextCell("context_cell", II));

  auto pe = [](int c, int r) { return "pe_c" + std::to_string(c) + "_r" + std::to_string(r); };
  for (int c = 0; c < cols; c++) {
    for (int r = 0; r < rows; r++) {
      Location loc = {static_cast<unsigned>(c + 1), static_cast<unsigned>(r + 1)};
      top->addSubModule(new GruPE(pe(c, r), loc, {N, E, S, W}, c < mac_cols, c >= cols - act_cols, II),
                        (c + 1.0) * mw, (r + 1.0) * mh, mw, mh);
      addContextCounter(top, pe(c, r), II);
    }
  }
  // Memory ports: one on each side of every row; port r takes addresses and data from every PE of
  // its edge column and returns data to that column's PE in row r (HyCUBE's left-port scheme).
  for (int r = 0; r < rows; r++) {
    for (const std::string side : {"mem_", "mem_right_"}) {
      const std::string m = side + std::to_string(r);
      Location loc = {static_cast<unsigned>(side == "mem_" ? 0 : cols + 1), static_cast<unsigned>(r + 1)};
      top->addSubModule(new MemPort(m, loc, rows, SIZE, 0, false, II), side == "mem_" ? 0 : (cols + 1.0) * mw,
                        (r + 1.0) * mh, mw, mh);
      addContextCounter(top, m, II);
    }
  }
  // IO pins on the top and bottom rows (kernel inputs).
  for (int c = 0; c < cols; c++) {
    for (const std::string side : {"io_top_", "io_bottom_"}) {
      const std::string io = side + std::to_string(c);
      Location loc = {static_cast<unsigned>(c + 1), static_cast<unsigned>(side == "io_top_" ? 0 : rows + 1)};
      top->addSubModule(new IO(io, loc, SIZE, II), (c + 1.0) * mw, side == "io_top_" ? 0 : (rows + 1.0) * mh, mw, mh);
      addContextCounter(top, io, II);
    }
  }
  // Nearest-neighbour links; edges go to IO (top/bottom) and memory ports (left/right).
  for (int c = 0; c < cols; c++) {
    for (int r = 0; r < rows; r++) {
      const std::string p = pe(c, r);
      if (r == 0) {
        top->addConnection("io_top_" + std::to_string(c) + ".out", p + ".inN");
        top->addConnection(p + ".outN", "io_top_" + std::to_string(c) + ".in");
      } else {
        top->addConnection(pe(c, r - 1) + ".outS", p + ".inN");
      }
      if (r == rows - 1) {
        top->addConnection("io_bottom_" + std::to_string(c) + ".out", p + ".inS");
        top->addConnection(p + ".outS", "io_bottom_" + std::to_string(c) + ".in");
      } else {
        top->addConnection(pe(c, r + 1) + ".outN", p + ".inS");
      }
      if (c == 0) {
        top->addConnection("mem_" + std::to_string(r) + ".out", p + ".inW");
        for (int m = 0; m < rows; m++) top->addConnection(p + ".outW", "mem_" + std::to_string(m) + ".in" + std::to_string(r));
      } else {
        top->addConnection(pe(c - 1, r) + ".outE", p + ".inW");
      }
      if (c == cols - 1) {
        top->addConnection("mem_right_" + std::to_string(r) + ".out", p + ".inE");
        for (int m = 0; m < rows; m++)
          top->addConnection(p + ".outE", "mem_right_" + std::to_string(m) + ".in" + std::to_string(r));
      } else {
        top->addConnection(pe(c + 1, r) + ".outW", p + ".inE");
      }
    }
  }
  return cgra_storage;
}
