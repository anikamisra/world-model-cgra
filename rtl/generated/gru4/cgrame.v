

module cgrame_caseStatement_10in_0latency_32b #(parameter contexts=1, parameter latency=1, parameter size=1) (
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  in0,
  in1,
  in2,
  in3,
  in4,
  in5,
  in6,
  in7,
  in8,
  in9,
  out,
  select
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input [size-1:0] in0;
    input [size-1:0] in1;
    input [size-1:0] in2;
    input [size-1:0] in3;
    input [size-1:0] in4;
    input [size-1:0] in5;
    input [size-1:0] in6;
    input [size-1:0] in7;
    input [size-1:0] in8;
    input [size-1:0] in9;
    output [size-1:0] out;
    input [3:0] select;
    reg [size-1:0] computation;
    reg [size-1:0] delay_ppln [latency-1:0];
    always @*
        case (select)
            0: computation = in0;
            1: computation = in1;
            2: computation = in2;
            3: computation = in3;
            4: computation = in4;
            5: computation = in5;
            6: computation = in6;
            7: computation = in7;
            8: computation = in8;
            9: computation = in9;
            default: computation = {size{1'bx}};
        endcase
    integer i;
    always @(posedge CGRA_Clock, posedge CGRA_Reset) begin
        if (CGRA_Reset) begin
            for (i=0; i < latency; i=i+1)
                delay_ppln[i] <= {size{1'b0}};
        end else if (CGRA_Enable) begin
            for (i=1; i < latency; i=i+1)
                delay_ppln[i] <= delay_ppln[i-1];
            delay_ppln[0] <= computation;
        end
    end

    generate
        if (latency > 0)
            assign out = delay_ppln[latency-1];
        else
            assign out = computation;
    endgenerate

endmodule //cgrame_caseStatement_10in_0latency_32b

module cgrame_caseStatement_2in_0latency_32b #(parameter contexts=1, parameter latency=1, parameter size=1) (
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  in0,
  in1,
  out,
  select
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input [size-1:0] in0;
    input [size-1:0] in1;
    output [size-1:0] out;
    input [0:0] select;
    reg [size-1:0] computation;
    reg [size-1:0] delay_ppln [latency-1:0];
    always @*
        case (select)
            0: computation = in0;
            1: computation = in1;
            default: computation = {size{1'bx}};
        endcase
    integer i;
    always @(posedge CGRA_Clock, posedge CGRA_Reset) begin
        if (CGRA_Reset) begin
            for (i=0; i < latency; i=i+1)
                delay_ppln[i] <= {size{1'b0}};
        end else if (CGRA_Enable) begin
            for (i=1; i < latency; i=i+1)
                delay_ppln[i] <= delay_ppln[i-1];
            delay_ppln[0] <= computation;
        end
    end

    generate
        if (latency > 0)
            assign out = delay_ppln[latency-1];
        else
            assign out = computation;
    endgenerate

endmodule //cgrame_caseStatement_2in_0latency_32b

module cgrame_op_lshr_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a >> b;


endmodule //cgrame_op_lshr_32b

module cgrame_configcell_context_II_1_1_size2 #(parameter contexts=1, parameter size=1) (
  ConfigIn,
  ConfigOut,
  Config_Clock,
  Config_Reset,
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  select
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input ConfigIn;
    input Config_Clock;
    input Config_Reset;
    output ConfigOut;
    output [size-1:0] select;
    reg [size-1:0] config_reg [contexts-1:0];

    reg [contexts-1:0] context_counter = {size{1'b0}};

    integer i;

    always @(posedge Config_Clock, posedge Config_Reset)
        if (Config_Reset) begin
            for (i = 0; i < contexts; i = i+1) begin
                config_reg[i] <= 'd0;
            end
        end
        else begin
            for (i = 0; i < contexts; i = i+1) begin
                if(i == 0) begin
                    config_reg[i] <= {ConfigIn,config_reg[i][size-1:1]};
                end
                else begin
                    config_reg[i] <= {config_reg[i-1][0],config_reg[i][size-1:1]};
                end
            end
        end

    assign select = config_reg[0];
    assign ConfigOut = config_reg[contexts-1][0];

endmodule //cgrame_configcell_context_II_1_1_size2

module cgrame_configcell_context_II_3_1_size1 #(parameter contexts=1, parameter size=1) (
  ConfigIn,
  ConfigOut,
  Config_Clock,
  Config_Reset,
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  Context,
  select
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input ConfigIn;
    input Config_Clock;
    input Config_Reset;
    input [$clog2(contexts)-1:0] Context;
    output ConfigOut;
    output [size-1:0] select;
    reg [size-1:0] config_reg [contexts-1:0];

    reg [contexts-1:0] context_counter = {size{1'b0}};

    integer i;

    always @(posedge Config_Clock, posedge Config_Reset)
        if (Config_Reset) begin
            for (i = 0; i < contexts; i = i+1) begin
                config_reg[i] <= 'd0;
            end
        end
        else begin
            for (i = 0; i < contexts; i = i+1) begin
                if(i == 0) begin
                    config_reg[i] <= ConfigIn;
                end
                else begin
                    config_reg[i] <= config_reg[i-1];
                end
            end
        end

    assign select = config_reg[Context];
    assign ConfigOut = config_reg[contexts-1][0];

endmodule //cgrame_configcell_context_II_3_1_size1

module cgrame_configcell_context_II_3_1_size3 #(parameter contexts=1, parameter size=1) (
  ConfigIn,
  ConfigOut,
  Config_Clock,
  Config_Reset,
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  Context,
  select
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input ConfigIn;
    input Config_Clock;
    input Config_Reset;
    input [$clog2(contexts)-1:0] Context;
    output ConfigOut;
    output [size-1:0] select;
    reg [size-1:0] config_reg [contexts-1:0];

    reg [contexts-1:0] context_counter = {size{1'b0}};

    integer i;

    always @(posedge Config_Clock, posedge Config_Reset)
        if (Config_Reset) begin
            for (i = 0; i < contexts; i = i+1) begin
                config_reg[i] <= 'd0;
            end
        end
        else begin
            for (i = 0; i < contexts; i = i+1) begin
                if(i == 0) begin
                    config_reg[i] <= {ConfigIn,config_reg[i][size-1:1]};
                end
                else begin
                    config_reg[i] <= {config_reg[i-1][0],config_reg[i][size-1:1]};
                end
            end
        end

    assign select = config_reg[Context];
    assign ConfigOut = config_reg[contexts-1][0];

endmodule //cgrame_configcell_context_II_3_1_size3

module cgrame_configcell_context_II_3_1_size2 #(parameter contexts=1, parameter size=1) (
  ConfigIn,
  ConfigOut,
  Config_Clock,
  Config_Reset,
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  Context,
  select
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input ConfigIn;
    input Config_Clock;
    input Config_Reset;
    input [$clog2(contexts)-1:0] Context;
    output ConfigOut;
    output [size-1:0] select;
    reg [size-1:0] config_reg [contexts-1:0];

    reg [contexts-1:0] context_counter = {size{1'b0}};

    integer i;

    always @(posedge Config_Clock, posedge Config_Reset)
        if (Config_Reset) begin
            for (i = 0; i < contexts; i = i+1) begin
                config_reg[i] <= 'd0;
            end
        end
        else begin
            for (i = 0; i < contexts; i = i+1) begin
                if(i == 0) begin
                    config_reg[i] <= {ConfigIn,config_reg[i][size-1:1]};
                end
                else begin
                    config_reg[i] <= {config_reg[i-1][0],config_reg[i][size-1:1]};
                end
            end
        end

    assign select = config_reg[Context];
    assign ConfigOut = config_reg[contexts-1][0];

endmodule //cgrame_configcell_context_II_3_1_size2

module cgrame_configcell_context_II_3_1_size32 #(parameter contexts=1, parameter size=1) (
  ConfigIn,
  ConfigOut,
  Config_Clock,
  Config_Reset,
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  Context,
  select
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input ConfigIn;
    input Config_Clock;
    input Config_Reset;
    input [$clog2(contexts)-1:0] Context;
    output ConfigOut;
    output [size-1:0] select;
    reg [size-1:0] config_reg [contexts-1:0];

    reg [contexts-1:0] context_counter = {size{1'b0}};

    integer i;

    always @(posedge Config_Clock, posedge Config_Reset)
        if (Config_Reset) begin
            for (i = 0; i < contexts; i = i+1) begin
                config_reg[i] <= 'd0;
            end
        end
        else begin
            for (i = 0; i < contexts; i = i+1) begin
                if(i == 0) begin
                    config_reg[i] <= {ConfigIn,config_reg[i][size-1:1]};
                end
                else begin
                    config_reg[i] <= {config_reg[i-1][0],config_reg[i][size-1:1]};
                end
            end
        end

    assign select = config_reg[Context];
    assign ConfigOut = config_reg[contexts-1][0];

endmodule //cgrame_configcell_context_II_3_1_size32

module cgrame_op_ashr_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = $signed(a) >>> b;


endmodule //cgrame_op_ashr_32b

module cgrame_configcell_context_II_3_1_size4 #(parameter contexts=1, parameter size=1) (
  ConfigIn,
  ConfigOut,
  Config_Clock,
  Config_Reset,
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  Context,
  select
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input ConfigIn;
    input Config_Clock;
    input Config_Reset;
    input [$clog2(contexts)-1:0] Context;
    output ConfigOut;
    output [size-1:0] select;
    reg [size-1:0] config_reg [contexts-1:0];

    reg [contexts-1:0] context_counter = {size{1'b0}};

    integer i;

    always @(posedge Config_Clock, posedge Config_Reset)
        if (Config_Reset) begin
            for (i = 0; i < contexts; i = i+1) begin
                config_reg[i] <= 'd0;
            end
        end
        else begin
            for (i = 0; i < contexts; i = i+1) begin
                if(i == 0) begin
                    config_reg[i] <= {ConfigIn,config_reg[i][size-1:1]};
                end
                else begin
                    config_reg[i] <= {config_reg[i-1][0],config_reg[i][size-1:1]};
                end
            end
        end

    assign select = config_reg[Context];
    assign ConfigOut = config_reg[contexts-1][0];

endmodule //cgrame_configcell_context_II_3_1_size4

module const_32b_U11 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  output [31:0] out
);
  //Wire declarations for instance 'ConstVal' (Module cgrame_configcell_context_II_3_1_size32)
  wire  ConstVal__CGRA_Clock;
  wire  ConstVal__CGRA_Enable;
  wire  ConstVal__CGRA_Reset;
  wire  ConstVal__ConfigIn;
  wire  ConstVal__ConfigOut;
  wire  ConstVal__Config_Clock;
  wire  ConstVal__Config_Reset;
  wire [1:0] ConstVal__Context;
  wire [31:0] ConstVal__select;
  cgrame_configcell_context_II_3_1_size32 #(.contexts(3),.size(32)) ConstVal(
    .CGRA_Clock(ConstVal__CGRA_Clock),
    .CGRA_Enable(ConstVal__CGRA_Enable),
    .CGRA_Reset(ConstVal__CGRA_Reset),
    .ConfigIn(ConstVal__ConfigIn),
    .ConfigOut(ConstVal__ConfigOut),
    .Config_Clock(ConstVal__Config_Clock),
    .Config_Reset(ConstVal__Config_Reset),
    .Context(ConstVal__Context),
    .select(ConstVal__select)
  );

  //All the connections
  assign ConstVal__CGRA_Clock = CGRA_Clock;
  assign ConstVal__CGRA_Reset = CGRA_Reset;
  assign ConstVal__CGRA_Enable = CGRA_Enable;
  assign ConstVal__Config_Clock = Config_Clock;
  assign ConstVal__Config_Reset = Config_Reset;
  assign ConstVal__Context[1:0] = Context[1:0];
  assign out[31:0] = ConstVal__select[31:0];
  assign ConstVal__ConfigIn = ConfigIn;
  assign ConfigOut = ConstVal__ConfigOut;

endmodule //const_32b_U11

module contextcell_U1 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  output [1:0] Context_Used
);
  //Wire declarations for instance 'ContextsUsed' (Module cgrame_configcell_context_II_1_1_size2)
  wire  ContextsUsed__CGRA_Clock;
  wire  ContextsUsed__CGRA_Enable;
  wire  ContextsUsed__CGRA_Reset;
  wire  ContextsUsed__ConfigIn;
  wire  ContextsUsed__ConfigOut;
  wire  ContextsUsed__Config_Clock;
  wire  ContextsUsed__Config_Reset;
  wire [1:0] ContextsUsed__select;
  cgrame_configcell_context_II_1_1_size2 #(.contexts(1),.size(2)) ContextsUsed(
    .CGRA_Clock(ContextsUsed__CGRA_Clock),
    .CGRA_Enable(ContextsUsed__CGRA_Enable),
    .CGRA_Reset(ContextsUsed__CGRA_Reset),
    .ConfigIn(ContextsUsed__ConfigIn),
    .ConfigOut(ContextsUsed__ConfigOut),
    .Config_Clock(ContextsUsed__Config_Clock),
    .Config_Reset(ContextsUsed__Config_Reset),
    .select(ContextsUsed__select)
  );

  //All the connections
  assign ContextsUsed__CGRA_Clock = CGRA_Clock;
  assign ContextsUsed__CGRA_Reset = CGRA_Reset;
  assign ContextsUsed__CGRA_Enable = CGRA_Enable;
  assign ContextsUsed__Config_Clock = Config_Clock;
  assign ContextsUsed__Config_Reset = Config_Reset;
  assign Context_Used[1:0] = ContextsUsed__select[1:0];
  assign ContextsUsed__ConfigIn = ConfigIn;
  assign ConfigOut = ContextsUsed__ConfigOut;

endmodule //contextcell_U1

module cgrame_contextcounter #(parameter contexts=1, parameter size=1) (
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  Context_Used,
  Context
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input [$clog2(contexts)-1:0] Context_Used;
    output reg [$clog2(contexts)-1:0] Context;

    integer i;

    always @(posedge CGRA_Clock, posedge CGRA_Reset)
        if (CGRA_Reset) begin
            Context <= 'd0;
        end
        else if (CGRA_Enable) begin
            if (Context < Context_Used) begin
                Context <= (Context+1);
            end
            else begin
                Context <= 'd0;
            end
        end

endmodule //cgrame_contextcounter

module cgrame_op_sub_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a - b;


endmodule //cgrame_op_sub_32b

module cgrame_mux_7to1_32b #(parameter contexts=1, parameter size=1) (
  in0,
  in1,
  in2,
  in3,
  in4,
  in5,
  in6,
  out,
  select
);
    input [size-1:0] in0;
    input [size-1:0] in1;
    input [size-1:0] in2;
    input [size-1:0] in3;
    input [size-1:0] in4;
    input [size-1:0] in5;
    input [size-1:0] in6;
    output reg [size-1:0] out;
    input [2:0] select;
    always @(*)
        case (select)
            0: out = in0;
            1: out = in1;
            2: out = in2;
            3: out = in3;
            4: out = in4;
            5: out = in5;
            6: out = in6;
            default: out = {size{1'bx}};
        endcase

endmodule //cgrame_mux_7to1_32b

module crossbar_7in_6out_32data_size_U12 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  input [31:0] in0,
  input [31:0] in1,
  input [31:0] in2,
  input [31:0] in3,
  input [31:0] in4,
  input [31:0] in5,
  input [31:0] in6,
  output [31:0] out0,
  output [31:0] out1,
  output [31:0] out2,
  output [31:0] out3,
  output [31:0] out4,
  output [31:0] out5
);
  //Wire declarations for instance 'Mux0config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux0config__CGRA_Clock;
  wire  Mux0config__CGRA_Enable;
  wire  Mux0config__CGRA_Reset;
  wire  Mux0config__ConfigIn;
  wire  Mux0config__ConfigOut;
  wire  Mux0config__Config_Clock;
  wire  Mux0config__Config_Reset;
  wire [1:0] Mux0config__Context;
  wire [2:0] Mux0config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux0config(
    .CGRA_Clock(Mux0config__CGRA_Clock),
    .CGRA_Enable(Mux0config__CGRA_Enable),
    .CGRA_Reset(Mux0config__CGRA_Reset),
    .ConfigIn(Mux0config__ConfigIn),
    .ConfigOut(Mux0config__ConfigOut),
    .Config_Clock(Mux0config__Config_Clock),
    .Config_Reset(Mux0config__Config_Reset),
    .Context(Mux0config__Context),
    .select(Mux0config__select)
  );

  //Wire declarations for instance 'Mux1config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux1config__CGRA_Clock;
  wire  Mux1config__CGRA_Enable;
  wire  Mux1config__CGRA_Reset;
  wire  Mux1config__ConfigIn;
  wire  Mux1config__ConfigOut;
  wire  Mux1config__Config_Clock;
  wire  Mux1config__Config_Reset;
  wire [1:0] Mux1config__Context;
  wire [2:0] Mux1config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux1config(
    .CGRA_Clock(Mux1config__CGRA_Clock),
    .CGRA_Enable(Mux1config__CGRA_Enable),
    .CGRA_Reset(Mux1config__CGRA_Reset),
    .ConfigIn(Mux1config__ConfigIn),
    .ConfigOut(Mux1config__ConfigOut),
    .Config_Clock(Mux1config__Config_Clock),
    .Config_Reset(Mux1config__Config_Reset),
    .Context(Mux1config__Context),
    .select(Mux1config__select)
  );

  //Wire declarations for instance 'Mux2config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux2config__CGRA_Clock;
  wire  Mux2config__CGRA_Enable;
  wire  Mux2config__CGRA_Reset;
  wire  Mux2config__ConfigIn;
  wire  Mux2config__ConfigOut;
  wire  Mux2config__Config_Clock;
  wire  Mux2config__Config_Reset;
  wire [1:0] Mux2config__Context;
  wire [2:0] Mux2config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux2config(
    .CGRA_Clock(Mux2config__CGRA_Clock),
    .CGRA_Enable(Mux2config__CGRA_Enable),
    .CGRA_Reset(Mux2config__CGRA_Reset),
    .ConfigIn(Mux2config__ConfigIn),
    .ConfigOut(Mux2config__ConfigOut),
    .Config_Clock(Mux2config__Config_Clock),
    .Config_Reset(Mux2config__Config_Reset),
    .Context(Mux2config__Context),
    .select(Mux2config__select)
  );

  //Wire declarations for instance 'Mux3config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux3config__CGRA_Clock;
  wire  Mux3config__CGRA_Enable;
  wire  Mux3config__CGRA_Reset;
  wire  Mux3config__ConfigIn;
  wire  Mux3config__ConfigOut;
  wire  Mux3config__Config_Clock;
  wire  Mux3config__Config_Reset;
  wire [1:0] Mux3config__Context;
  wire [2:0] Mux3config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux3config(
    .CGRA_Clock(Mux3config__CGRA_Clock),
    .CGRA_Enable(Mux3config__CGRA_Enable),
    .CGRA_Reset(Mux3config__CGRA_Reset),
    .ConfigIn(Mux3config__ConfigIn),
    .ConfigOut(Mux3config__ConfigOut),
    .Config_Clock(Mux3config__Config_Clock),
    .Config_Reset(Mux3config__Config_Reset),
    .Context(Mux3config__Context),
    .select(Mux3config__select)
  );

  //Wire declarations for instance 'Mux4config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux4config__CGRA_Clock;
  wire  Mux4config__CGRA_Enable;
  wire  Mux4config__CGRA_Reset;
  wire  Mux4config__ConfigIn;
  wire  Mux4config__ConfigOut;
  wire  Mux4config__Config_Clock;
  wire  Mux4config__Config_Reset;
  wire [1:0] Mux4config__Context;
  wire [2:0] Mux4config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux4config(
    .CGRA_Clock(Mux4config__CGRA_Clock),
    .CGRA_Enable(Mux4config__CGRA_Enable),
    .CGRA_Reset(Mux4config__CGRA_Reset),
    .ConfigIn(Mux4config__ConfigIn),
    .ConfigOut(Mux4config__ConfigOut),
    .Config_Clock(Mux4config__Config_Clock),
    .Config_Reset(Mux4config__Config_Reset),
    .Context(Mux4config__Context),
    .select(Mux4config__select)
  );

  //Wire declarations for instance 'Mux5config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux5config__CGRA_Clock;
  wire  Mux5config__CGRA_Enable;
  wire  Mux5config__CGRA_Reset;
  wire  Mux5config__ConfigIn;
  wire  Mux5config__ConfigOut;
  wire  Mux5config__Config_Clock;
  wire  Mux5config__Config_Reset;
  wire [1:0] Mux5config__Context;
  wire [2:0] Mux5config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux5config(
    .CGRA_Clock(Mux5config__CGRA_Clock),
    .CGRA_Enable(Mux5config__CGRA_Enable),
    .CGRA_Reset(Mux5config__CGRA_Reset),
    .ConfigIn(Mux5config__ConfigIn),
    .ConfigOut(Mux5config__ConfigOut),
    .Config_Clock(Mux5config__Config_Clock),
    .Config_Reset(Mux5config__Config_Reset),
    .Context(Mux5config__Context),
    .select(Mux5config__select)
  );

  //Wire declarations for instance 'mux_0' (Module cgrame_mux_7to1_32b)
  wire [31:0] mux_0__in0;
  wire [31:0] mux_0__in1;
  wire [31:0] mux_0__in2;
  wire [31:0] mux_0__in3;
  wire [31:0] mux_0__in4;
  wire [31:0] mux_0__in5;
  wire [31:0] mux_0__in6;
  wire [31:0] mux_0__out;
  wire [2:0] mux_0__select;
  cgrame_mux_7to1_32b #(.contexts(3),.size(32)) mux_0(
    .in0(mux_0__in0),
    .in1(mux_0__in1),
    .in2(mux_0__in2),
    .in3(mux_0__in3),
    .in4(mux_0__in4),
    .in5(mux_0__in5),
    .in6(mux_0__in6),
    .out(mux_0__out),
    .select(mux_0__select)
  );

  //Wire declarations for instance 'mux_1' (Module cgrame_mux_7to1_32b)
  wire [31:0] mux_1__in0;
  wire [31:0] mux_1__in1;
  wire [31:0] mux_1__in2;
  wire [31:0] mux_1__in3;
  wire [31:0] mux_1__in4;
  wire [31:0] mux_1__in5;
  wire [31:0] mux_1__in6;
  wire [31:0] mux_1__out;
  wire [2:0] mux_1__select;
  cgrame_mux_7to1_32b #(.contexts(3),.size(32)) mux_1(
    .in0(mux_1__in0),
    .in1(mux_1__in1),
    .in2(mux_1__in2),
    .in3(mux_1__in3),
    .in4(mux_1__in4),
    .in5(mux_1__in5),
    .in6(mux_1__in6),
    .out(mux_1__out),
    .select(mux_1__select)
  );

  //Wire declarations for instance 'mux_2' (Module cgrame_mux_7to1_32b)
  wire [31:0] mux_2__in0;
  wire [31:0] mux_2__in1;
  wire [31:0] mux_2__in2;
  wire [31:0] mux_2__in3;
  wire [31:0] mux_2__in4;
  wire [31:0] mux_2__in5;
  wire [31:0] mux_2__in6;
  wire [31:0] mux_2__out;
  wire [2:0] mux_2__select;
  cgrame_mux_7to1_32b #(.contexts(3),.size(32)) mux_2(
    .in0(mux_2__in0),
    .in1(mux_2__in1),
    .in2(mux_2__in2),
    .in3(mux_2__in3),
    .in4(mux_2__in4),
    .in5(mux_2__in5),
    .in6(mux_2__in6),
    .out(mux_2__out),
    .select(mux_2__select)
  );

  //Wire declarations for instance 'mux_3' (Module cgrame_mux_7to1_32b)
  wire [31:0] mux_3__in0;
  wire [31:0] mux_3__in1;
  wire [31:0] mux_3__in2;
  wire [31:0] mux_3__in3;
  wire [31:0] mux_3__in4;
  wire [31:0] mux_3__in5;
  wire [31:0] mux_3__in6;
  wire [31:0] mux_3__out;
  wire [2:0] mux_3__select;
  cgrame_mux_7to1_32b #(.contexts(3),.size(32)) mux_3(
    .in0(mux_3__in0),
    .in1(mux_3__in1),
    .in2(mux_3__in2),
    .in3(mux_3__in3),
    .in4(mux_3__in4),
    .in5(mux_3__in5),
    .in6(mux_3__in6),
    .out(mux_3__out),
    .select(mux_3__select)
  );

  //Wire declarations for instance 'mux_4' (Module cgrame_mux_7to1_32b)
  wire [31:0] mux_4__in0;
  wire [31:0] mux_4__in1;
  wire [31:0] mux_4__in2;
  wire [31:0] mux_4__in3;
  wire [31:0] mux_4__in4;
  wire [31:0] mux_4__in5;
  wire [31:0] mux_4__in6;
  wire [31:0] mux_4__out;
  wire [2:0] mux_4__select;
  cgrame_mux_7to1_32b #(.contexts(3),.size(32)) mux_4(
    .in0(mux_4__in0),
    .in1(mux_4__in1),
    .in2(mux_4__in2),
    .in3(mux_4__in3),
    .in4(mux_4__in4),
    .in5(mux_4__in5),
    .in6(mux_4__in6),
    .out(mux_4__out),
    .select(mux_4__select)
  );

  //Wire declarations for instance 'mux_5' (Module cgrame_mux_7to1_32b)
  wire [31:0] mux_5__in0;
  wire [31:0] mux_5__in1;
  wire [31:0] mux_5__in2;
  wire [31:0] mux_5__in3;
  wire [31:0] mux_5__in4;
  wire [31:0] mux_5__in5;
  wire [31:0] mux_5__in6;
  wire [31:0] mux_5__out;
  wire [2:0] mux_5__select;
  cgrame_mux_7to1_32b #(.contexts(3),.size(32)) mux_5(
    .in0(mux_5__in0),
    .in1(mux_5__in1),
    .in2(mux_5__in2),
    .in3(mux_5__in3),
    .in4(mux_5__in4),
    .in5(mux_5__in5),
    .in6(mux_5__in6),
    .out(mux_5__out),
    .select(mux_5__select)
  );

  //All the connections
  assign Mux0config__CGRA_Clock = CGRA_Clock;
  assign Mux1config__CGRA_Clock = CGRA_Clock;
  assign Mux2config__CGRA_Clock = CGRA_Clock;
  assign Mux3config__CGRA_Clock = CGRA_Clock;
  assign Mux4config__CGRA_Clock = CGRA_Clock;
  assign Mux5config__CGRA_Clock = CGRA_Clock;
  assign Mux0config__CGRA_Reset = CGRA_Reset;
  assign Mux1config__CGRA_Reset = CGRA_Reset;
  assign Mux2config__CGRA_Reset = CGRA_Reset;
  assign Mux3config__CGRA_Reset = CGRA_Reset;
  assign Mux4config__CGRA_Reset = CGRA_Reset;
  assign Mux5config__CGRA_Reset = CGRA_Reset;
  assign Mux0config__CGRA_Enable = CGRA_Enable;
  assign Mux1config__CGRA_Enable = CGRA_Enable;
  assign Mux2config__CGRA_Enable = CGRA_Enable;
  assign Mux3config__CGRA_Enable = CGRA_Enable;
  assign Mux4config__CGRA_Enable = CGRA_Enable;
  assign Mux5config__CGRA_Enable = CGRA_Enable;
  assign Mux0config__Config_Clock = Config_Clock;
  assign Mux1config__Config_Clock = Config_Clock;
  assign Mux2config__Config_Clock = Config_Clock;
  assign Mux3config__Config_Clock = Config_Clock;
  assign Mux4config__Config_Clock = Config_Clock;
  assign Mux5config__Config_Clock = Config_Clock;
  assign Mux0config__Config_Reset = Config_Reset;
  assign Mux1config__Config_Reset = Config_Reset;
  assign Mux2config__Config_Reset = Config_Reset;
  assign Mux3config__Config_Reset = Config_Reset;
  assign Mux4config__Config_Reset = Config_Reset;
  assign Mux5config__Config_Reset = Config_Reset;
  assign out0[31:0] = mux_0__out[31:0];
  assign out1[31:0] = mux_1__out[31:0];
  assign out2[31:0] = mux_2__out[31:0];
  assign out3[31:0] = mux_3__out[31:0];
  assign out4[31:0] = mux_4__out[31:0];
  assign out5[31:0] = mux_5__out[31:0];
  assign Mux0config__Context[1:0] = Context[1:0];
  assign Mux1config__Context[1:0] = Context[1:0];
  assign Mux2config__Context[1:0] = Context[1:0];
  assign Mux3config__Context[1:0] = Context[1:0];
  assign Mux4config__Context[1:0] = Context[1:0];
  assign Mux5config__Context[1:0] = Context[1:0];
  assign mux_0__in0[31:0] = in0[31:0];
  assign mux_1__in0[31:0] = in0[31:0];
  assign mux_2__in0[31:0] = in0[31:0];
  assign mux_3__in0[31:0] = in0[31:0];
  assign mux_4__in0[31:0] = in0[31:0];
  assign mux_5__in0[31:0] = in0[31:0];
  assign mux_0__in1[31:0] = in1[31:0];
  assign mux_1__in1[31:0] = in1[31:0];
  assign mux_2__in1[31:0] = in1[31:0];
  assign mux_3__in1[31:0] = in1[31:0];
  assign mux_4__in1[31:0] = in1[31:0];
  assign mux_5__in1[31:0] = in1[31:0];
  assign mux_0__in2[31:0] = in2[31:0];
  assign mux_1__in2[31:0] = in2[31:0];
  assign mux_2__in2[31:0] = in2[31:0];
  assign mux_3__in2[31:0] = in2[31:0];
  assign mux_4__in2[31:0] = in2[31:0];
  assign mux_5__in2[31:0] = in2[31:0];
  assign mux_0__in3[31:0] = in3[31:0];
  assign mux_1__in3[31:0] = in3[31:0];
  assign mux_2__in3[31:0] = in3[31:0];
  assign mux_3__in3[31:0] = in3[31:0];
  assign mux_4__in3[31:0] = in3[31:0];
  assign mux_5__in3[31:0] = in3[31:0];
  assign mux_0__in4[31:0] = in4[31:0];
  assign mux_1__in4[31:0] = in4[31:0];
  assign mux_2__in4[31:0] = in4[31:0];
  assign mux_3__in4[31:0] = in4[31:0];
  assign mux_4__in4[31:0] = in4[31:0];
  assign mux_5__in4[31:0] = in4[31:0];
  assign mux_0__in5[31:0] = in5[31:0];
  assign mux_1__in5[31:0] = in5[31:0];
  assign mux_2__in5[31:0] = in5[31:0];
  assign mux_3__in5[31:0] = in5[31:0];
  assign mux_4__in5[31:0] = in5[31:0];
  assign mux_5__in5[31:0] = in5[31:0];
  assign mux_0__in6[31:0] = in6[31:0];
  assign mux_1__in6[31:0] = in6[31:0];
  assign mux_2__in6[31:0] = in6[31:0];
  assign mux_3__in6[31:0] = in6[31:0];
  assign mux_4__in6[31:0] = in6[31:0];
  assign mux_5__in6[31:0] = in6[31:0];
  assign mux_0__select[2:0] = Mux0config__select[2:0];
  assign mux_1__select[2:0] = Mux1config__select[2:0];
  assign mux_2__select[2:0] = Mux2config__select[2:0];
  assign mux_3__select[2:0] = Mux3config__select[2:0];
  assign mux_4__select[2:0] = Mux4config__select[2:0];
  assign mux_5__select[2:0] = Mux5config__select[2:0];
  assign Mux0config__ConfigIn = ConfigIn;
  assign Mux1config__ConfigIn = Mux0config__ConfigOut;
  assign Mux2config__ConfigIn = Mux1config__ConfigOut;
  assign Mux3config__ConfigIn = Mux2config__ConfigOut;
  assign Mux4config__ConfigIn = Mux3config__ConfigOut;
  assign Mux5config__ConfigIn = Mux4config__ConfigOut;
  assign ConfigOut = Mux5config__ConfigOut;

endmodule //crossbar_7in_6out_32data_size_U12

module cgrame_memUnit_32b #(parameter contexts=1, parameter size=1) (
  addr,
  data_in,
  data_out,
  w_rq,
  addr_to_ram,
  data_in_to_ram,
  data_out_from_ram,
  w_rq_to_ram
);
    input [size-1:0] addr;
    input [size-1:0] data_in;
    output [size-1:0] data_out;
    input [0:0] w_rq;
    output [size-1:0] addr_to_ram;
    output [size-1:0] data_in_to_ram;
    input [size-1:0] data_out_from_ram;
    output [0:0] w_rq_to_ram;
    assign addr_to_ram = addr;
    assign data_in_to_ram = data_in;
    assign w_rq_to_ram = w_rq;
    assign data_out = data_out_from_ram;

endmodule //cgrame_memUnit_32b

module cgrame_mux_2to1_32b #(parameter contexts=1, parameter size=1) (
  in0,
  in1,
  out,
  select
);
    input [size-1:0] in0;
    input [size-1:0] in1;
    output reg [size-1:0] out;
    input [0:0] select;
    always @(*)
        case (select)
            0: out = in0;
            1: out = in1;
            default: out = {size{1'bx}};
        endcase

endmodule //cgrame_mux_2to1_32b

module cgrame_mux_4to1_32b #(parameter contexts=1, parameter size=1) (
  in0,
  in1,
  in2,
  in3,
  out,
  select
);
    input [size-1:0] in0;
    input [size-1:0] in1;
    input [size-1:0] in2;
    input [size-1:0] in3;
    output reg [size-1:0] out;
    input [1:0] select;
    always @(*)
        case (select)
            0: out = in0;
            1: out = in1;
            2: out = in2;
            3: out = in3;
            default: out = {size{1'bx}};
        endcase

endmodule //cgrame_mux_4to1_32b

module memoryPort_4connect_32b_U4 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  input [31:0] in0,
  input [31:0] in1,
  input [31:0] in2,
  input [31:0] in3,
  output [31:0] mem_unit_addr_to_ram,
  output [31:0] mem_unit_data_in_to_ram,
  input [31:0] mem_unit_data_out_from_ram,
  output [0:0] mem_unit_w_rq_to_ram,
  output [31:0] out
);
  //Wire declarations for instance 'MuxAddr' (Module cgrame_configcell_context_II_3_1_size2)
  wire  MuxAddr__CGRA_Clock;
  wire  MuxAddr__CGRA_Enable;
  wire  MuxAddr__CGRA_Reset;
  wire  MuxAddr__ConfigIn;
  wire  MuxAddr__ConfigOut;
  wire  MuxAddr__Config_Clock;
  wire  MuxAddr__Config_Reset;
  wire [1:0] MuxAddr__Context;
  wire [1:0] MuxAddr__select;
  cgrame_configcell_context_II_3_1_size2 #(.contexts(3),.size(2)) MuxAddr(
    .CGRA_Clock(MuxAddr__CGRA_Clock),
    .CGRA_Enable(MuxAddr__CGRA_Enable),
    .CGRA_Reset(MuxAddr__CGRA_Reset),
    .ConfigIn(MuxAddr__ConfigIn),
    .ConfigOut(MuxAddr__ConfigOut),
    .Config_Clock(MuxAddr__Config_Clock),
    .Config_Reset(MuxAddr__Config_Reset),
    .Context(MuxAddr__Context),
    .select(MuxAddr__select)
  );

  //Wire declarations for instance 'MuxData' (Module cgrame_configcell_context_II_3_1_size2)
  wire  MuxData__CGRA_Clock;
  wire  MuxData__CGRA_Enable;
  wire  MuxData__CGRA_Reset;
  wire  MuxData__ConfigIn;
  wire  MuxData__ConfigOut;
  wire  MuxData__Config_Clock;
  wire  MuxData__Config_Reset;
  wire [1:0] MuxData__Context;
  wire [1:0] MuxData__select;
  cgrame_configcell_context_II_3_1_size2 #(.contexts(3),.size(2)) MuxData(
    .CGRA_Clock(MuxData__CGRA_Clock),
    .CGRA_Enable(MuxData__CGRA_Enable),
    .CGRA_Reset(MuxData__CGRA_Reset),
    .ConfigIn(MuxData__ConfigIn),
    .ConfigOut(MuxData__ConfigOut),
    .Config_Clock(MuxData__Config_Clock),
    .Config_Reset(MuxData__Config_Reset),
    .Context(MuxData__Context),
    .select(MuxData__select)
  );

  //Wire declarations for instance 'WriteRq' (Module cgrame_configcell_context_II_3_1_size1)
  wire  WriteRq__CGRA_Clock;
  wire  WriteRq__CGRA_Enable;
  wire  WriteRq__CGRA_Reset;
  wire  WriteRq__ConfigIn;
  wire  WriteRq__ConfigOut;
  wire  WriteRq__Config_Clock;
  wire  WriteRq__Config_Reset;
  wire [1:0] WriteRq__Context;
  wire [0:0] WriteRq__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) WriteRq(
    .CGRA_Clock(WriteRq__CGRA_Clock),
    .CGRA_Enable(WriteRq__CGRA_Enable),
    .CGRA_Reset(WriteRq__CGRA_Reset),
    .ConfigIn(WriteRq__ConfigIn),
    .ConfigOut(WriteRq__ConfigOut),
    .Config_Clock(WriteRq__Config_Clock),
    .Config_Reset(WriteRq__Config_Reset),
    .Context(WriteRq__Context),
    .select(WriteRq__select)
  );

  //Wire declarations for instance 'mem_unit' (Module cgrame_memUnit_32b)
  wire [31:0] mem_unit__addr;
  wire [31:0] mem_unit__addr_to_ram;
  wire [31:0] mem_unit__data_in;
  wire [31:0] mem_unit__data_in_to_ram;
  wire [31:0] mem_unit__data_out;
  wire [31:0] mem_unit__data_out_from_ram;
  wire [0:0] mem_unit__w_rq;
  wire [0:0] mem_unit__w_rq_to_ram;
  cgrame_memUnit_32b #(.contexts(3),.size(32)) mem_unit(
    .addr(mem_unit__addr),
    .addr_to_ram(mem_unit__addr_to_ram),
    .data_in(mem_unit__data_in),
    .data_in_to_ram(mem_unit__data_in_to_ram),
    .data_out(mem_unit__data_out),
    .data_out_from_ram(mem_unit__data_out_from_ram),
    .w_rq(mem_unit__w_rq),
    .w_rq_to_ram(mem_unit__w_rq_to_ram)
  );

  //Wire declarations for instance 'mux_addr' (Module cgrame_mux_4to1_32b)
  wire [31:0] mux_addr__in0;
  wire [31:0] mux_addr__in1;
  wire [31:0] mux_addr__in2;
  wire [31:0] mux_addr__in3;
  wire [31:0] mux_addr__out;
  wire [1:0] mux_addr__select;
  cgrame_mux_4to1_32b #(.contexts(3),.size(32)) mux_addr(
    .in0(mux_addr__in0),
    .in1(mux_addr__in1),
    .in2(mux_addr__in2),
    .in3(mux_addr__in3),
    .out(mux_addr__out),
    .select(mux_addr__select)
  );

  //Wire declarations for instance 'mux_data' (Module cgrame_mux_4to1_32b)
  wire [31:0] mux_data__in0;
  wire [31:0] mux_data__in1;
  wire [31:0] mux_data__in2;
  wire [31:0] mux_data__in3;
  wire [31:0] mux_data__out;
  wire [1:0] mux_data__select;
  cgrame_mux_4to1_32b #(.contexts(3),.size(32)) mux_data(
    .in0(mux_data__in0),
    .in1(mux_data__in1),
    .in2(mux_data__in2),
    .in3(mux_data__in3),
    .out(mux_data__out),
    .select(mux_data__select)
  );

  //All the connections
  assign MuxAddr__CGRA_Clock = CGRA_Clock;
  assign MuxData__CGRA_Clock = CGRA_Clock;
  assign WriteRq__CGRA_Clock = CGRA_Clock;
  assign MuxAddr__CGRA_Reset = CGRA_Reset;
  assign MuxData__CGRA_Reset = CGRA_Reset;
  assign WriteRq__CGRA_Reset = CGRA_Reset;
  assign MuxAddr__CGRA_Enable = CGRA_Enable;
  assign MuxData__CGRA_Enable = CGRA_Enable;
  assign WriteRq__CGRA_Enable = CGRA_Enable;
  assign MuxAddr__Config_Clock = Config_Clock;
  assign MuxData__Config_Clock = Config_Clock;
  assign WriteRq__Config_Clock = Config_Clock;
  assign MuxAddr__Config_Reset = Config_Reset;
  assign MuxData__Config_Reset = Config_Reset;
  assign WriteRq__Config_Reset = Config_Reset;
  assign WriteRq__Context[1:0] = Context[1:0];
  assign MuxData__Context[1:0] = Context[1:0];
  assign MuxAddr__Context[1:0] = Context[1:0];
  assign mux_data__in0[31:0] = in0[31:0];
  assign mux_addr__in0[31:0] = in0[31:0];
  assign mux_data__in1[31:0] = in1[31:0];
  assign mux_addr__in1[31:0] = in1[31:0];
  assign mux_data__in2[31:0] = in2[31:0];
  assign mux_addr__in2[31:0] = in2[31:0];
  assign mux_data__in3[31:0] = in3[31:0];
  assign mux_addr__in3[31:0] = in3[31:0];
  assign out[31:0] = mem_unit__data_out[31:0];
  assign mem_unit__addr[31:0] = mux_addr__out[31:0];
  assign mem_unit__data_in[31:0] = mux_data__out[31:0];
  assign mux_addr__select[1:0] = MuxAddr__select[1:0];
  assign mux_data__select[1:0] = MuxData__select[1:0];
  assign mem_unit__w_rq[0:0] = WriteRq__select[0:0];
  assign MuxAddr__ConfigIn = ConfigIn;
  assign MuxData__ConfigIn = MuxAddr__ConfigOut;
  assign WriteRq__ConfigIn = MuxData__ConfigOut;
  assign ConfigOut = WriteRq__ConfigOut;
  assign mem_unit_addr_to_ram[31:0] = mem_unit__addr_to_ram[31:0];
  assign mem_unit_data_in_to_ram[31:0] = mem_unit__data_in_to_ram[31:0];
  assign mem_unit__data_out_from_ram[31:0] = mem_unit_data_out_from_ram[31:0];
  assign mem_unit_w_rq_to_ram[0:0] = mem_unit__w_rq_to_ram[0:0];

endmodule //memoryPort_4connect_32b_U4

module cgrame_op_multiply_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a * b;


endmodule //cgrame_op_multiply_32b

module cgrame_mux_8to1_32b #(parameter contexts=1, parameter size=1) (
  in0,
  in1,
  in2,
  in3,
  in4,
  in5,
  in6,
  in7,
  out,
  select
);
    input [size-1:0] in0;
    input [size-1:0] in1;
    input [size-1:0] in2;
    input [size-1:0] in3;
    input [size-1:0] in4;
    input [size-1:0] in5;
    input [size-1:0] in6;
    input [size-1:0] in7;
    output reg [size-1:0] out;
    input [2:0] select;
    always @(*)
        case (select)
            0: out = in0;
            1: out = in1;
            2: out = in2;
            3: out = in3;
            4: out = in4;
            5: out = in5;
            6: out = in6;
            7: out = in7;
            default: out = {size{1'bx}};
        endcase

endmodule //cgrame_mux_8to1_32b

module crossbar_8in_7out_32data_size_U19 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  input [31:0] in0,
  input [31:0] in1,
  input [31:0] in2,
  input [31:0] in3,
  input [31:0] in4,
  input [31:0] in5,
  input [31:0] in6,
  input [31:0] in7,
  output [31:0] out0,
  output [31:0] out1,
  output [31:0] out2,
  output [31:0] out3,
  output [31:0] out4,
  output [31:0] out5,
  output [31:0] out6
);
  //Wire declarations for instance 'Mux0config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux0config__CGRA_Clock;
  wire  Mux0config__CGRA_Enable;
  wire  Mux0config__CGRA_Reset;
  wire  Mux0config__ConfigIn;
  wire  Mux0config__ConfigOut;
  wire  Mux0config__Config_Clock;
  wire  Mux0config__Config_Reset;
  wire [1:0] Mux0config__Context;
  wire [2:0] Mux0config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux0config(
    .CGRA_Clock(Mux0config__CGRA_Clock),
    .CGRA_Enable(Mux0config__CGRA_Enable),
    .CGRA_Reset(Mux0config__CGRA_Reset),
    .ConfigIn(Mux0config__ConfigIn),
    .ConfigOut(Mux0config__ConfigOut),
    .Config_Clock(Mux0config__Config_Clock),
    .Config_Reset(Mux0config__Config_Reset),
    .Context(Mux0config__Context),
    .select(Mux0config__select)
  );

  //Wire declarations for instance 'Mux1config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux1config__CGRA_Clock;
  wire  Mux1config__CGRA_Enable;
  wire  Mux1config__CGRA_Reset;
  wire  Mux1config__ConfigIn;
  wire  Mux1config__ConfigOut;
  wire  Mux1config__Config_Clock;
  wire  Mux1config__Config_Reset;
  wire [1:0] Mux1config__Context;
  wire [2:0] Mux1config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux1config(
    .CGRA_Clock(Mux1config__CGRA_Clock),
    .CGRA_Enable(Mux1config__CGRA_Enable),
    .CGRA_Reset(Mux1config__CGRA_Reset),
    .ConfigIn(Mux1config__ConfigIn),
    .ConfigOut(Mux1config__ConfigOut),
    .Config_Clock(Mux1config__Config_Clock),
    .Config_Reset(Mux1config__Config_Reset),
    .Context(Mux1config__Context),
    .select(Mux1config__select)
  );

  //Wire declarations for instance 'Mux2config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux2config__CGRA_Clock;
  wire  Mux2config__CGRA_Enable;
  wire  Mux2config__CGRA_Reset;
  wire  Mux2config__ConfigIn;
  wire  Mux2config__ConfigOut;
  wire  Mux2config__Config_Clock;
  wire  Mux2config__Config_Reset;
  wire [1:0] Mux2config__Context;
  wire [2:0] Mux2config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux2config(
    .CGRA_Clock(Mux2config__CGRA_Clock),
    .CGRA_Enable(Mux2config__CGRA_Enable),
    .CGRA_Reset(Mux2config__CGRA_Reset),
    .ConfigIn(Mux2config__ConfigIn),
    .ConfigOut(Mux2config__ConfigOut),
    .Config_Clock(Mux2config__Config_Clock),
    .Config_Reset(Mux2config__Config_Reset),
    .Context(Mux2config__Context),
    .select(Mux2config__select)
  );

  //Wire declarations for instance 'Mux3config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux3config__CGRA_Clock;
  wire  Mux3config__CGRA_Enable;
  wire  Mux3config__CGRA_Reset;
  wire  Mux3config__ConfigIn;
  wire  Mux3config__ConfigOut;
  wire  Mux3config__Config_Clock;
  wire  Mux3config__Config_Reset;
  wire [1:0] Mux3config__Context;
  wire [2:0] Mux3config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux3config(
    .CGRA_Clock(Mux3config__CGRA_Clock),
    .CGRA_Enable(Mux3config__CGRA_Enable),
    .CGRA_Reset(Mux3config__CGRA_Reset),
    .ConfigIn(Mux3config__ConfigIn),
    .ConfigOut(Mux3config__ConfigOut),
    .Config_Clock(Mux3config__Config_Clock),
    .Config_Reset(Mux3config__Config_Reset),
    .Context(Mux3config__Context),
    .select(Mux3config__select)
  );

  //Wire declarations for instance 'Mux4config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux4config__CGRA_Clock;
  wire  Mux4config__CGRA_Enable;
  wire  Mux4config__CGRA_Reset;
  wire  Mux4config__ConfigIn;
  wire  Mux4config__ConfigOut;
  wire  Mux4config__Config_Clock;
  wire  Mux4config__Config_Reset;
  wire [1:0] Mux4config__Context;
  wire [2:0] Mux4config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux4config(
    .CGRA_Clock(Mux4config__CGRA_Clock),
    .CGRA_Enable(Mux4config__CGRA_Enable),
    .CGRA_Reset(Mux4config__CGRA_Reset),
    .ConfigIn(Mux4config__ConfigIn),
    .ConfigOut(Mux4config__ConfigOut),
    .Config_Clock(Mux4config__Config_Clock),
    .Config_Reset(Mux4config__Config_Reset),
    .Context(Mux4config__Context),
    .select(Mux4config__select)
  );

  //Wire declarations for instance 'Mux5config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux5config__CGRA_Clock;
  wire  Mux5config__CGRA_Enable;
  wire  Mux5config__CGRA_Reset;
  wire  Mux5config__ConfigIn;
  wire  Mux5config__ConfigOut;
  wire  Mux5config__Config_Clock;
  wire  Mux5config__Config_Reset;
  wire [1:0] Mux5config__Context;
  wire [2:0] Mux5config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux5config(
    .CGRA_Clock(Mux5config__CGRA_Clock),
    .CGRA_Enable(Mux5config__CGRA_Enable),
    .CGRA_Reset(Mux5config__CGRA_Reset),
    .ConfigIn(Mux5config__ConfigIn),
    .ConfigOut(Mux5config__ConfigOut),
    .Config_Clock(Mux5config__Config_Clock),
    .Config_Reset(Mux5config__Config_Reset),
    .Context(Mux5config__Context),
    .select(Mux5config__select)
  );

  //Wire declarations for instance 'Mux6config' (Module cgrame_configcell_context_II_3_1_size3)
  wire  Mux6config__CGRA_Clock;
  wire  Mux6config__CGRA_Enable;
  wire  Mux6config__CGRA_Reset;
  wire  Mux6config__ConfigIn;
  wire  Mux6config__ConfigOut;
  wire  Mux6config__Config_Clock;
  wire  Mux6config__Config_Reset;
  wire [1:0] Mux6config__Context;
  wire [2:0] Mux6config__select;
  cgrame_configcell_context_II_3_1_size3 #(.contexts(3),.size(3)) Mux6config(
    .CGRA_Clock(Mux6config__CGRA_Clock),
    .CGRA_Enable(Mux6config__CGRA_Enable),
    .CGRA_Reset(Mux6config__CGRA_Reset),
    .ConfigIn(Mux6config__ConfigIn),
    .ConfigOut(Mux6config__ConfigOut),
    .Config_Clock(Mux6config__Config_Clock),
    .Config_Reset(Mux6config__Config_Reset),
    .Context(Mux6config__Context),
    .select(Mux6config__select)
  );

  //Wire declarations for instance 'mux_0' (Module cgrame_mux_8to1_32b)
  wire [31:0] mux_0__in0;
  wire [31:0] mux_0__in1;
  wire [31:0] mux_0__in2;
  wire [31:0] mux_0__in3;
  wire [31:0] mux_0__in4;
  wire [31:0] mux_0__in5;
  wire [31:0] mux_0__in6;
  wire [31:0] mux_0__in7;
  wire [31:0] mux_0__out;
  wire [2:0] mux_0__select;
  cgrame_mux_8to1_32b #(.contexts(3),.size(32)) mux_0(
    .in0(mux_0__in0),
    .in1(mux_0__in1),
    .in2(mux_0__in2),
    .in3(mux_0__in3),
    .in4(mux_0__in4),
    .in5(mux_0__in5),
    .in6(mux_0__in6),
    .in7(mux_0__in7),
    .out(mux_0__out),
    .select(mux_0__select)
  );

  //Wire declarations for instance 'mux_1' (Module cgrame_mux_8to1_32b)
  wire [31:0] mux_1__in0;
  wire [31:0] mux_1__in1;
  wire [31:0] mux_1__in2;
  wire [31:0] mux_1__in3;
  wire [31:0] mux_1__in4;
  wire [31:0] mux_1__in5;
  wire [31:0] mux_1__in6;
  wire [31:0] mux_1__in7;
  wire [31:0] mux_1__out;
  wire [2:0] mux_1__select;
  cgrame_mux_8to1_32b #(.contexts(3),.size(32)) mux_1(
    .in0(mux_1__in0),
    .in1(mux_1__in1),
    .in2(mux_1__in2),
    .in3(mux_1__in3),
    .in4(mux_1__in4),
    .in5(mux_1__in5),
    .in6(mux_1__in6),
    .in7(mux_1__in7),
    .out(mux_1__out),
    .select(mux_1__select)
  );

  //Wire declarations for instance 'mux_2' (Module cgrame_mux_8to1_32b)
  wire [31:0] mux_2__in0;
  wire [31:0] mux_2__in1;
  wire [31:0] mux_2__in2;
  wire [31:0] mux_2__in3;
  wire [31:0] mux_2__in4;
  wire [31:0] mux_2__in5;
  wire [31:0] mux_2__in6;
  wire [31:0] mux_2__in7;
  wire [31:0] mux_2__out;
  wire [2:0] mux_2__select;
  cgrame_mux_8to1_32b #(.contexts(3),.size(32)) mux_2(
    .in0(mux_2__in0),
    .in1(mux_2__in1),
    .in2(mux_2__in2),
    .in3(mux_2__in3),
    .in4(mux_2__in4),
    .in5(mux_2__in5),
    .in6(mux_2__in6),
    .in7(mux_2__in7),
    .out(mux_2__out),
    .select(mux_2__select)
  );

  //Wire declarations for instance 'mux_3' (Module cgrame_mux_8to1_32b)
  wire [31:0] mux_3__in0;
  wire [31:0] mux_3__in1;
  wire [31:0] mux_3__in2;
  wire [31:0] mux_3__in3;
  wire [31:0] mux_3__in4;
  wire [31:0] mux_3__in5;
  wire [31:0] mux_3__in6;
  wire [31:0] mux_3__in7;
  wire [31:0] mux_3__out;
  wire [2:0] mux_3__select;
  cgrame_mux_8to1_32b #(.contexts(3),.size(32)) mux_3(
    .in0(mux_3__in0),
    .in1(mux_3__in1),
    .in2(mux_3__in2),
    .in3(mux_3__in3),
    .in4(mux_3__in4),
    .in5(mux_3__in5),
    .in6(mux_3__in6),
    .in7(mux_3__in7),
    .out(mux_3__out),
    .select(mux_3__select)
  );

  //Wire declarations for instance 'mux_4' (Module cgrame_mux_8to1_32b)
  wire [31:0] mux_4__in0;
  wire [31:0] mux_4__in1;
  wire [31:0] mux_4__in2;
  wire [31:0] mux_4__in3;
  wire [31:0] mux_4__in4;
  wire [31:0] mux_4__in5;
  wire [31:0] mux_4__in6;
  wire [31:0] mux_4__in7;
  wire [31:0] mux_4__out;
  wire [2:0] mux_4__select;
  cgrame_mux_8to1_32b #(.contexts(3),.size(32)) mux_4(
    .in0(mux_4__in0),
    .in1(mux_4__in1),
    .in2(mux_4__in2),
    .in3(mux_4__in3),
    .in4(mux_4__in4),
    .in5(mux_4__in5),
    .in6(mux_4__in6),
    .in7(mux_4__in7),
    .out(mux_4__out),
    .select(mux_4__select)
  );

  //Wire declarations for instance 'mux_5' (Module cgrame_mux_8to1_32b)
  wire [31:0] mux_5__in0;
  wire [31:0] mux_5__in1;
  wire [31:0] mux_5__in2;
  wire [31:0] mux_5__in3;
  wire [31:0] mux_5__in4;
  wire [31:0] mux_5__in5;
  wire [31:0] mux_5__in6;
  wire [31:0] mux_5__in7;
  wire [31:0] mux_5__out;
  wire [2:0] mux_5__select;
  cgrame_mux_8to1_32b #(.contexts(3),.size(32)) mux_5(
    .in0(mux_5__in0),
    .in1(mux_5__in1),
    .in2(mux_5__in2),
    .in3(mux_5__in3),
    .in4(mux_5__in4),
    .in5(mux_5__in5),
    .in6(mux_5__in6),
    .in7(mux_5__in7),
    .out(mux_5__out),
    .select(mux_5__select)
  );

  //Wire declarations for instance 'mux_6' (Module cgrame_mux_8to1_32b)
  wire [31:0] mux_6__in0;
  wire [31:0] mux_6__in1;
  wire [31:0] mux_6__in2;
  wire [31:0] mux_6__in3;
  wire [31:0] mux_6__in4;
  wire [31:0] mux_6__in5;
  wire [31:0] mux_6__in6;
  wire [31:0] mux_6__in7;
  wire [31:0] mux_6__out;
  wire [2:0] mux_6__select;
  cgrame_mux_8to1_32b #(.contexts(3),.size(32)) mux_6(
    .in0(mux_6__in0),
    .in1(mux_6__in1),
    .in2(mux_6__in2),
    .in3(mux_6__in3),
    .in4(mux_6__in4),
    .in5(mux_6__in5),
    .in6(mux_6__in6),
    .in7(mux_6__in7),
    .out(mux_6__out),
    .select(mux_6__select)
  );

  //All the connections
  assign Mux0config__CGRA_Clock = CGRA_Clock;
  assign Mux1config__CGRA_Clock = CGRA_Clock;
  assign Mux2config__CGRA_Clock = CGRA_Clock;
  assign Mux3config__CGRA_Clock = CGRA_Clock;
  assign Mux4config__CGRA_Clock = CGRA_Clock;
  assign Mux5config__CGRA_Clock = CGRA_Clock;
  assign Mux6config__CGRA_Clock = CGRA_Clock;
  assign Mux0config__CGRA_Reset = CGRA_Reset;
  assign Mux1config__CGRA_Reset = CGRA_Reset;
  assign Mux2config__CGRA_Reset = CGRA_Reset;
  assign Mux3config__CGRA_Reset = CGRA_Reset;
  assign Mux4config__CGRA_Reset = CGRA_Reset;
  assign Mux5config__CGRA_Reset = CGRA_Reset;
  assign Mux6config__CGRA_Reset = CGRA_Reset;
  assign Mux0config__CGRA_Enable = CGRA_Enable;
  assign Mux1config__CGRA_Enable = CGRA_Enable;
  assign Mux2config__CGRA_Enable = CGRA_Enable;
  assign Mux3config__CGRA_Enable = CGRA_Enable;
  assign Mux4config__CGRA_Enable = CGRA_Enable;
  assign Mux5config__CGRA_Enable = CGRA_Enable;
  assign Mux6config__CGRA_Enable = CGRA_Enable;
  assign Mux0config__Config_Clock = Config_Clock;
  assign Mux1config__Config_Clock = Config_Clock;
  assign Mux2config__Config_Clock = Config_Clock;
  assign Mux3config__Config_Clock = Config_Clock;
  assign Mux4config__Config_Clock = Config_Clock;
  assign Mux5config__Config_Clock = Config_Clock;
  assign Mux6config__Config_Clock = Config_Clock;
  assign Mux0config__Config_Reset = Config_Reset;
  assign Mux1config__Config_Reset = Config_Reset;
  assign Mux2config__Config_Reset = Config_Reset;
  assign Mux3config__Config_Reset = Config_Reset;
  assign Mux4config__Config_Reset = Config_Reset;
  assign Mux5config__Config_Reset = Config_Reset;
  assign Mux6config__Config_Reset = Config_Reset;
  assign out0[31:0] = mux_0__out[31:0];
  assign out1[31:0] = mux_1__out[31:0];
  assign out2[31:0] = mux_2__out[31:0];
  assign out3[31:0] = mux_3__out[31:0];
  assign out4[31:0] = mux_4__out[31:0];
  assign out5[31:0] = mux_5__out[31:0];
  assign out6[31:0] = mux_6__out[31:0];
  assign Mux0config__Context[1:0] = Context[1:0];
  assign Mux1config__Context[1:0] = Context[1:0];
  assign Mux2config__Context[1:0] = Context[1:0];
  assign Mux3config__Context[1:0] = Context[1:0];
  assign Mux4config__Context[1:0] = Context[1:0];
  assign Mux5config__Context[1:0] = Context[1:0];
  assign Mux6config__Context[1:0] = Context[1:0];
  assign mux_0__in0[31:0] = in0[31:0];
  assign mux_1__in0[31:0] = in0[31:0];
  assign mux_2__in0[31:0] = in0[31:0];
  assign mux_3__in0[31:0] = in0[31:0];
  assign mux_4__in0[31:0] = in0[31:0];
  assign mux_5__in0[31:0] = in0[31:0];
  assign mux_6__in0[31:0] = in0[31:0];
  assign mux_0__in1[31:0] = in1[31:0];
  assign mux_1__in1[31:0] = in1[31:0];
  assign mux_2__in1[31:0] = in1[31:0];
  assign mux_3__in1[31:0] = in1[31:0];
  assign mux_4__in1[31:0] = in1[31:0];
  assign mux_5__in1[31:0] = in1[31:0];
  assign mux_6__in1[31:0] = in1[31:0];
  assign mux_0__in2[31:0] = in2[31:0];
  assign mux_1__in2[31:0] = in2[31:0];
  assign mux_2__in2[31:0] = in2[31:0];
  assign mux_3__in2[31:0] = in2[31:0];
  assign mux_4__in2[31:0] = in2[31:0];
  assign mux_5__in2[31:0] = in2[31:0];
  assign mux_6__in2[31:0] = in2[31:0];
  assign mux_0__in3[31:0] = in3[31:0];
  assign mux_1__in3[31:0] = in3[31:0];
  assign mux_2__in3[31:0] = in3[31:0];
  assign mux_3__in3[31:0] = in3[31:0];
  assign mux_4__in3[31:0] = in3[31:0];
  assign mux_5__in3[31:0] = in3[31:0];
  assign mux_6__in3[31:0] = in3[31:0];
  assign mux_0__in4[31:0] = in4[31:0];
  assign mux_1__in4[31:0] = in4[31:0];
  assign mux_2__in4[31:0] = in4[31:0];
  assign mux_3__in4[31:0] = in4[31:0];
  assign mux_4__in4[31:0] = in4[31:0];
  assign mux_5__in4[31:0] = in4[31:0];
  assign mux_6__in4[31:0] = in4[31:0];
  assign mux_0__in5[31:0] = in5[31:0];
  assign mux_1__in5[31:0] = in5[31:0];
  assign mux_2__in5[31:0] = in5[31:0];
  assign mux_3__in5[31:0] = in5[31:0];
  assign mux_4__in5[31:0] = in5[31:0];
  assign mux_5__in5[31:0] = in5[31:0];
  assign mux_6__in5[31:0] = in5[31:0];
  assign mux_0__in6[31:0] = in6[31:0];
  assign mux_1__in6[31:0] = in6[31:0];
  assign mux_2__in6[31:0] = in6[31:0];
  assign mux_3__in6[31:0] = in6[31:0];
  assign mux_4__in6[31:0] = in6[31:0];
  assign mux_5__in6[31:0] = in6[31:0];
  assign mux_6__in6[31:0] = in6[31:0];
  assign mux_0__in7[31:0] = in7[31:0];
  assign mux_1__in7[31:0] = in7[31:0];
  assign mux_2__in7[31:0] = in7[31:0];
  assign mux_3__in7[31:0] = in7[31:0];
  assign mux_4__in7[31:0] = in7[31:0];
  assign mux_5__in7[31:0] = in7[31:0];
  assign mux_6__in7[31:0] = in7[31:0];
  assign mux_0__select[2:0] = Mux0config__select[2:0];
  assign mux_1__select[2:0] = Mux1config__select[2:0];
  assign mux_2__select[2:0] = Mux2config__select[2:0];
  assign mux_3__select[2:0] = Mux3config__select[2:0];
  assign mux_4__select[2:0] = Mux4config__select[2:0];
  assign mux_5__select[2:0] = Mux5config__select[2:0];
  assign mux_6__select[2:0] = Mux6config__select[2:0];
  assign Mux0config__ConfigIn = ConfigIn;
  assign Mux1config__ConfigIn = Mux0config__ConfigOut;
  assign Mux2config__ConfigIn = Mux1config__ConfigOut;
  assign Mux3config__ConfigIn = Mux2config__ConfigOut;
  assign Mux4config__ConfigIn = Mux3config__ConfigOut;
  assign Mux5config__ConfigIn = Mux4config__ConfigOut;
  assign Mux6config__ConfigIn = Mux5config__ConfigOut;
  assign ConfigOut = Mux6config__ConfigOut;

endmodule //crossbar_8in_7out_32data_size_U19

module cgrame_mux_9to1_32b #(parameter contexts=1, parameter size=1) (
  in0,
  in1,
  in2,
  in3,
  in4,
  in5,
  in6,
  in7,
  in8,
  out,
  select
);
    input [size-1:0] in0;
    input [size-1:0] in1;
    input [size-1:0] in2;
    input [size-1:0] in3;
    input [size-1:0] in4;
    input [size-1:0] in5;
    input [size-1:0] in6;
    input [size-1:0] in7;
    input [size-1:0] in8;
    output reg [size-1:0] out;
    input [3:0] select;
    always @(*)
        case (select)
            0: out = in0;
            1: out = in1;
            2: out = in2;
            3: out = in3;
            4: out = in4;
            5: out = in5;
            6: out = in6;
            7: out = in7;
            8: out = in8;
            default: out = {size{1'bx}};
        endcase

endmodule //cgrame_mux_9to1_32b

module crossbar_9in_6out_32data_size_U17 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  input [31:0] in0,
  input [31:0] in1,
  input [31:0] in2,
  input [31:0] in3,
  input [31:0] in4,
  input [31:0] in5,
  input [31:0] in6,
  input [31:0] in7,
  input [31:0] in8,
  output [31:0] out0,
  output [31:0] out1,
  output [31:0] out2,
  output [31:0] out3,
  output [31:0] out4,
  output [31:0] out5
);
  //Wire declarations for instance 'Mux0config' (Module cgrame_configcell_context_II_3_1_size4)
  wire  Mux0config__CGRA_Clock;
  wire  Mux0config__CGRA_Enable;
  wire  Mux0config__CGRA_Reset;
  wire  Mux0config__ConfigIn;
  wire  Mux0config__ConfigOut;
  wire  Mux0config__Config_Clock;
  wire  Mux0config__Config_Reset;
  wire [1:0] Mux0config__Context;
  wire [3:0] Mux0config__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) Mux0config(
    .CGRA_Clock(Mux0config__CGRA_Clock),
    .CGRA_Enable(Mux0config__CGRA_Enable),
    .CGRA_Reset(Mux0config__CGRA_Reset),
    .ConfigIn(Mux0config__ConfigIn),
    .ConfigOut(Mux0config__ConfigOut),
    .Config_Clock(Mux0config__Config_Clock),
    .Config_Reset(Mux0config__Config_Reset),
    .Context(Mux0config__Context),
    .select(Mux0config__select)
  );

  //Wire declarations for instance 'Mux1config' (Module cgrame_configcell_context_II_3_1_size4)
  wire  Mux1config__CGRA_Clock;
  wire  Mux1config__CGRA_Enable;
  wire  Mux1config__CGRA_Reset;
  wire  Mux1config__ConfigIn;
  wire  Mux1config__ConfigOut;
  wire  Mux1config__Config_Clock;
  wire  Mux1config__Config_Reset;
  wire [1:0] Mux1config__Context;
  wire [3:0] Mux1config__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) Mux1config(
    .CGRA_Clock(Mux1config__CGRA_Clock),
    .CGRA_Enable(Mux1config__CGRA_Enable),
    .CGRA_Reset(Mux1config__CGRA_Reset),
    .ConfigIn(Mux1config__ConfigIn),
    .ConfigOut(Mux1config__ConfigOut),
    .Config_Clock(Mux1config__Config_Clock),
    .Config_Reset(Mux1config__Config_Reset),
    .Context(Mux1config__Context),
    .select(Mux1config__select)
  );

  //Wire declarations for instance 'Mux2config' (Module cgrame_configcell_context_II_3_1_size4)
  wire  Mux2config__CGRA_Clock;
  wire  Mux2config__CGRA_Enable;
  wire  Mux2config__CGRA_Reset;
  wire  Mux2config__ConfigIn;
  wire  Mux2config__ConfigOut;
  wire  Mux2config__Config_Clock;
  wire  Mux2config__Config_Reset;
  wire [1:0] Mux2config__Context;
  wire [3:0] Mux2config__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) Mux2config(
    .CGRA_Clock(Mux2config__CGRA_Clock),
    .CGRA_Enable(Mux2config__CGRA_Enable),
    .CGRA_Reset(Mux2config__CGRA_Reset),
    .ConfigIn(Mux2config__ConfigIn),
    .ConfigOut(Mux2config__ConfigOut),
    .Config_Clock(Mux2config__Config_Clock),
    .Config_Reset(Mux2config__Config_Reset),
    .Context(Mux2config__Context),
    .select(Mux2config__select)
  );

  //Wire declarations for instance 'Mux3config' (Module cgrame_configcell_context_II_3_1_size4)
  wire  Mux3config__CGRA_Clock;
  wire  Mux3config__CGRA_Enable;
  wire  Mux3config__CGRA_Reset;
  wire  Mux3config__ConfigIn;
  wire  Mux3config__ConfigOut;
  wire  Mux3config__Config_Clock;
  wire  Mux3config__Config_Reset;
  wire [1:0] Mux3config__Context;
  wire [3:0] Mux3config__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) Mux3config(
    .CGRA_Clock(Mux3config__CGRA_Clock),
    .CGRA_Enable(Mux3config__CGRA_Enable),
    .CGRA_Reset(Mux3config__CGRA_Reset),
    .ConfigIn(Mux3config__ConfigIn),
    .ConfigOut(Mux3config__ConfigOut),
    .Config_Clock(Mux3config__Config_Clock),
    .Config_Reset(Mux3config__Config_Reset),
    .Context(Mux3config__Context),
    .select(Mux3config__select)
  );

  //Wire declarations for instance 'Mux4config' (Module cgrame_configcell_context_II_3_1_size4)
  wire  Mux4config__CGRA_Clock;
  wire  Mux4config__CGRA_Enable;
  wire  Mux4config__CGRA_Reset;
  wire  Mux4config__ConfigIn;
  wire  Mux4config__ConfigOut;
  wire  Mux4config__Config_Clock;
  wire  Mux4config__Config_Reset;
  wire [1:0] Mux4config__Context;
  wire [3:0] Mux4config__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) Mux4config(
    .CGRA_Clock(Mux4config__CGRA_Clock),
    .CGRA_Enable(Mux4config__CGRA_Enable),
    .CGRA_Reset(Mux4config__CGRA_Reset),
    .ConfigIn(Mux4config__ConfigIn),
    .ConfigOut(Mux4config__ConfigOut),
    .Config_Clock(Mux4config__Config_Clock),
    .Config_Reset(Mux4config__Config_Reset),
    .Context(Mux4config__Context),
    .select(Mux4config__select)
  );

  //Wire declarations for instance 'Mux5config' (Module cgrame_configcell_context_II_3_1_size4)
  wire  Mux5config__CGRA_Clock;
  wire  Mux5config__CGRA_Enable;
  wire  Mux5config__CGRA_Reset;
  wire  Mux5config__ConfigIn;
  wire  Mux5config__ConfigOut;
  wire  Mux5config__Config_Clock;
  wire  Mux5config__Config_Reset;
  wire [1:0] Mux5config__Context;
  wire [3:0] Mux5config__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) Mux5config(
    .CGRA_Clock(Mux5config__CGRA_Clock),
    .CGRA_Enable(Mux5config__CGRA_Enable),
    .CGRA_Reset(Mux5config__CGRA_Reset),
    .ConfigIn(Mux5config__ConfigIn),
    .ConfigOut(Mux5config__ConfigOut),
    .Config_Clock(Mux5config__Config_Clock),
    .Config_Reset(Mux5config__Config_Reset),
    .Context(Mux5config__Context),
    .select(Mux5config__select)
  );

  //Wire declarations for instance 'mux_0' (Module cgrame_mux_9to1_32b)
  wire [31:0] mux_0__in0;
  wire [31:0] mux_0__in1;
  wire [31:0] mux_0__in2;
  wire [31:0] mux_0__in3;
  wire [31:0] mux_0__in4;
  wire [31:0] mux_0__in5;
  wire [31:0] mux_0__in6;
  wire [31:0] mux_0__in7;
  wire [31:0] mux_0__in8;
  wire [31:0] mux_0__out;
  wire [3:0] mux_0__select;
  cgrame_mux_9to1_32b #(.contexts(3),.size(32)) mux_0(
    .in0(mux_0__in0),
    .in1(mux_0__in1),
    .in2(mux_0__in2),
    .in3(mux_0__in3),
    .in4(mux_0__in4),
    .in5(mux_0__in5),
    .in6(mux_0__in6),
    .in7(mux_0__in7),
    .in8(mux_0__in8),
    .out(mux_0__out),
    .select(mux_0__select)
  );

  //Wire declarations for instance 'mux_1' (Module cgrame_mux_9to1_32b)
  wire [31:0] mux_1__in0;
  wire [31:0] mux_1__in1;
  wire [31:0] mux_1__in2;
  wire [31:0] mux_1__in3;
  wire [31:0] mux_1__in4;
  wire [31:0] mux_1__in5;
  wire [31:0] mux_1__in6;
  wire [31:0] mux_1__in7;
  wire [31:0] mux_1__in8;
  wire [31:0] mux_1__out;
  wire [3:0] mux_1__select;
  cgrame_mux_9to1_32b #(.contexts(3),.size(32)) mux_1(
    .in0(mux_1__in0),
    .in1(mux_1__in1),
    .in2(mux_1__in2),
    .in3(mux_1__in3),
    .in4(mux_1__in4),
    .in5(mux_1__in5),
    .in6(mux_1__in6),
    .in7(mux_1__in7),
    .in8(mux_1__in8),
    .out(mux_1__out),
    .select(mux_1__select)
  );

  //Wire declarations for instance 'mux_2' (Module cgrame_mux_9to1_32b)
  wire [31:0] mux_2__in0;
  wire [31:0] mux_2__in1;
  wire [31:0] mux_2__in2;
  wire [31:0] mux_2__in3;
  wire [31:0] mux_2__in4;
  wire [31:0] mux_2__in5;
  wire [31:0] mux_2__in6;
  wire [31:0] mux_2__in7;
  wire [31:0] mux_2__in8;
  wire [31:0] mux_2__out;
  wire [3:0] mux_2__select;
  cgrame_mux_9to1_32b #(.contexts(3),.size(32)) mux_2(
    .in0(mux_2__in0),
    .in1(mux_2__in1),
    .in2(mux_2__in2),
    .in3(mux_2__in3),
    .in4(mux_2__in4),
    .in5(mux_2__in5),
    .in6(mux_2__in6),
    .in7(mux_2__in7),
    .in8(mux_2__in8),
    .out(mux_2__out),
    .select(mux_2__select)
  );

  //Wire declarations for instance 'mux_3' (Module cgrame_mux_9to1_32b)
  wire [31:0] mux_3__in0;
  wire [31:0] mux_3__in1;
  wire [31:0] mux_3__in2;
  wire [31:0] mux_3__in3;
  wire [31:0] mux_3__in4;
  wire [31:0] mux_3__in5;
  wire [31:0] mux_3__in6;
  wire [31:0] mux_3__in7;
  wire [31:0] mux_3__in8;
  wire [31:0] mux_3__out;
  wire [3:0] mux_3__select;
  cgrame_mux_9to1_32b #(.contexts(3),.size(32)) mux_3(
    .in0(mux_3__in0),
    .in1(mux_3__in1),
    .in2(mux_3__in2),
    .in3(mux_3__in3),
    .in4(mux_3__in4),
    .in5(mux_3__in5),
    .in6(mux_3__in6),
    .in7(mux_3__in7),
    .in8(mux_3__in8),
    .out(mux_3__out),
    .select(mux_3__select)
  );

  //Wire declarations for instance 'mux_4' (Module cgrame_mux_9to1_32b)
  wire [31:0] mux_4__in0;
  wire [31:0] mux_4__in1;
  wire [31:0] mux_4__in2;
  wire [31:0] mux_4__in3;
  wire [31:0] mux_4__in4;
  wire [31:0] mux_4__in5;
  wire [31:0] mux_4__in6;
  wire [31:0] mux_4__in7;
  wire [31:0] mux_4__in8;
  wire [31:0] mux_4__out;
  wire [3:0] mux_4__select;
  cgrame_mux_9to1_32b #(.contexts(3),.size(32)) mux_4(
    .in0(mux_4__in0),
    .in1(mux_4__in1),
    .in2(mux_4__in2),
    .in3(mux_4__in3),
    .in4(mux_4__in4),
    .in5(mux_4__in5),
    .in6(mux_4__in6),
    .in7(mux_4__in7),
    .in8(mux_4__in8),
    .out(mux_4__out),
    .select(mux_4__select)
  );

  //Wire declarations for instance 'mux_5' (Module cgrame_mux_9to1_32b)
  wire [31:0] mux_5__in0;
  wire [31:0] mux_5__in1;
  wire [31:0] mux_5__in2;
  wire [31:0] mux_5__in3;
  wire [31:0] mux_5__in4;
  wire [31:0] mux_5__in5;
  wire [31:0] mux_5__in6;
  wire [31:0] mux_5__in7;
  wire [31:0] mux_5__in8;
  wire [31:0] mux_5__out;
  wire [3:0] mux_5__select;
  cgrame_mux_9to1_32b #(.contexts(3),.size(32)) mux_5(
    .in0(mux_5__in0),
    .in1(mux_5__in1),
    .in2(mux_5__in2),
    .in3(mux_5__in3),
    .in4(mux_5__in4),
    .in5(mux_5__in5),
    .in6(mux_5__in6),
    .in7(mux_5__in7),
    .in8(mux_5__in8),
    .out(mux_5__out),
    .select(mux_5__select)
  );

  //All the connections
  assign Mux0config__CGRA_Clock = CGRA_Clock;
  assign Mux1config__CGRA_Clock = CGRA_Clock;
  assign Mux2config__CGRA_Clock = CGRA_Clock;
  assign Mux3config__CGRA_Clock = CGRA_Clock;
  assign Mux4config__CGRA_Clock = CGRA_Clock;
  assign Mux5config__CGRA_Clock = CGRA_Clock;
  assign Mux0config__CGRA_Reset = CGRA_Reset;
  assign Mux1config__CGRA_Reset = CGRA_Reset;
  assign Mux2config__CGRA_Reset = CGRA_Reset;
  assign Mux3config__CGRA_Reset = CGRA_Reset;
  assign Mux4config__CGRA_Reset = CGRA_Reset;
  assign Mux5config__CGRA_Reset = CGRA_Reset;
  assign Mux0config__CGRA_Enable = CGRA_Enable;
  assign Mux1config__CGRA_Enable = CGRA_Enable;
  assign Mux2config__CGRA_Enable = CGRA_Enable;
  assign Mux3config__CGRA_Enable = CGRA_Enable;
  assign Mux4config__CGRA_Enable = CGRA_Enable;
  assign Mux5config__CGRA_Enable = CGRA_Enable;
  assign Mux0config__Config_Clock = Config_Clock;
  assign Mux1config__Config_Clock = Config_Clock;
  assign Mux2config__Config_Clock = Config_Clock;
  assign Mux3config__Config_Clock = Config_Clock;
  assign Mux4config__Config_Clock = Config_Clock;
  assign Mux5config__Config_Clock = Config_Clock;
  assign Mux0config__Config_Reset = Config_Reset;
  assign Mux1config__Config_Reset = Config_Reset;
  assign Mux2config__Config_Reset = Config_Reset;
  assign Mux3config__Config_Reset = Config_Reset;
  assign Mux4config__Config_Reset = Config_Reset;
  assign Mux5config__Config_Reset = Config_Reset;
  assign out0[31:0] = mux_0__out[31:0];
  assign out1[31:0] = mux_1__out[31:0];
  assign out2[31:0] = mux_2__out[31:0];
  assign out3[31:0] = mux_3__out[31:0];
  assign out4[31:0] = mux_4__out[31:0];
  assign out5[31:0] = mux_5__out[31:0];
  assign Mux0config__Context[1:0] = Context[1:0];
  assign Mux1config__Context[1:0] = Context[1:0];
  assign Mux2config__Context[1:0] = Context[1:0];
  assign Mux3config__Context[1:0] = Context[1:0];
  assign Mux4config__Context[1:0] = Context[1:0];
  assign Mux5config__Context[1:0] = Context[1:0];
  assign mux_0__in0[31:0] = in0[31:0];
  assign mux_1__in0[31:0] = in0[31:0];
  assign mux_2__in0[31:0] = in0[31:0];
  assign mux_3__in0[31:0] = in0[31:0];
  assign mux_4__in0[31:0] = in0[31:0];
  assign mux_5__in0[31:0] = in0[31:0];
  assign mux_0__in1[31:0] = in1[31:0];
  assign mux_1__in1[31:0] = in1[31:0];
  assign mux_2__in1[31:0] = in1[31:0];
  assign mux_3__in1[31:0] = in1[31:0];
  assign mux_4__in1[31:0] = in1[31:0];
  assign mux_5__in1[31:0] = in1[31:0];
  assign mux_0__in2[31:0] = in2[31:0];
  assign mux_1__in2[31:0] = in2[31:0];
  assign mux_2__in2[31:0] = in2[31:0];
  assign mux_3__in2[31:0] = in2[31:0];
  assign mux_4__in2[31:0] = in2[31:0];
  assign mux_5__in2[31:0] = in2[31:0];
  assign mux_0__in3[31:0] = in3[31:0];
  assign mux_1__in3[31:0] = in3[31:0];
  assign mux_2__in3[31:0] = in3[31:0];
  assign mux_3__in3[31:0] = in3[31:0];
  assign mux_4__in3[31:0] = in3[31:0];
  assign mux_5__in3[31:0] = in3[31:0];
  assign mux_0__in4[31:0] = in4[31:0];
  assign mux_1__in4[31:0] = in4[31:0];
  assign mux_2__in4[31:0] = in4[31:0];
  assign mux_3__in4[31:0] = in4[31:0];
  assign mux_4__in4[31:0] = in4[31:0];
  assign mux_5__in4[31:0] = in4[31:0];
  assign mux_0__in5[31:0] = in5[31:0];
  assign mux_1__in5[31:0] = in5[31:0];
  assign mux_2__in5[31:0] = in5[31:0];
  assign mux_3__in5[31:0] = in5[31:0];
  assign mux_4__in5[31:0] = in5[31:0];
  assign mux_5__in5[31:0] = in5[31:0];
  assign mux_0__in6[31:0] = in6[31:0];
  assign mux_1__in6[31:0] = in6[31:0];
  assign mux_2__in6[31:0] = in6[31:0];
  assign mux_3__in6[31:0] = in6[31:0];
  assign mux_4__in6[31:0] = in6[31:0];
  assign mux_5__in6[31:0] = in6[31:0];
  assign mux_0__in7[31:0] = in7[31:0];
  assign mux_1__in7[31:0] = in7[31:0];
  assign mux_2__in7[31:0] = in7[31:0];
  assign mux_3__in7[31:0] = in7[31:0];
  assign mux_4__in7[31:0] = in7[31:0];
  assign mux_5__in7[31:0] = in7[31:0];
  assign mux_0__in8[31:0] = in8[31:0];
  assign mux_1__in8[31:0] = in8[31:0];
  assign mux_2__in8[31:0] = in8[31:0];
  assign mux_3__in8[31:0] = in8[31:0];
  assign mux_4__in8[31:0] = in8[31:0];
  assign mux_5__in8[31:0] = in8[31:0];
  assign mux_0__select[3:0] = Mux0config__select[3:0];
  assign mux_1__select[3:0] = Mux1config__select[3:0];
  assign mux_2__select[3:0] = Mux2config__select[3:0];
  assign mux_3__select[3:0] = Mux3config__select[3:0];
  assign mux_4__select[3:0] = Mux4config__select[3:0];
  assign mux_5__select[3:0] = Mux5config__select[3:0];
  assign Mux0config__ConfigIn = ConfigIn;
  assign Mux1config__ConfigIn = Mux0config__ConfigOut;
  assign Mux2config__ConfigIn = Mux1config__ConfigOut;
  assign Mux3config__ConfigIn = Mux2config__ConfigOut;
  assign Mux4config__ConfigIn = Mux3config__ConfigOut;
  assign Mux5config__ConfigIn = Mux4config__ConfigOut;
  assign ConfigOut = Mux5config__ConfigOut;

endmodule //crossbar_9in_6out_32data_size_U17

module cgrame_op_act16_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    // act16: b[0] = 0 tanh, 1 sigmoid (spec 3.1). a[15:0] holds a Q4.11 value.
    reg [15:0] tb [0:127];
    reg [15:0] ts [0:127];
    initial begin
      tb[0] = 16'd0; ts[0] = 16'd32725;
      tb[1] = 16'd2045; ts[1] = 16'd32471;
      tb[2] = 16'd4075; ts[2] = 16'd31971;
      tb[3] = 16'd6073; ts[3] = 16'd31240;
      tb[4] = 16'd8025; ts[4] = 16'd30299;
      tb[5] = 16'd9919; ts[5] = 16'd29175;
      tb[6] = 16'd11743; ts[6] = 16'd27899;
      tb[7] = 16'd13486; ts[7] = 16'd26501;
      tb[8] = 16'd15143; ts[8] = 16'd25015;
      tb[9] = 16'd16706; ts[9] = 16'd23472;
      tb[10] = 16'd18173; ts[10] = 16'd21902;
      tb[11] = 16'd19542; ts[11] = 16'd20329;
      tb[12] = 16'd20813; ts[12] = 16'd18779;
      tb[13] = 16'd21986; ts[13] = 16'd17269;
      tb[14] = 16'd23066; ts[14] = 16'd15816;
      tb[15] = 16'd24054; ts[15] = 16'd14430;
      tb[16] = 16'd24956; ts[16] = 16'd13120;
      tb[17] = 16'd25776; ts[17] = 16'd11892;
      tb[18] = 16'd26519; ts[18] = 16'd10748;
      tb[19] = 16'd27191; ts[19] = 16'd9690;
      tb[20] = 16'd27797; ts[20] = 16'd8715;
      tb[21] = 16'd28341; ts[21] = 16'd7822;
      tb[22] = 16'd28830; ts[22] = 16'd7008;
      tb[23] = 16'd29268; ts[23] = 16'd6268;
      tb[24] = 16'd29660; ts[24] = 16'd5597;
      tb[25] = 16'd30010; ts[25] = 16'd4992;
      tb[26] = 16'd30322; ts[26] = 16'd4447;
      tb[27] = 16'd30600; ts[27] = 16'd3957;
      tb[28] = 16'd30847; ts[28] = 16'd3518;
      tb[29] = 16'd31067; ts[29] = 16'd3125;
      tb[30] = 16'd31262; ts[30] = 16'd2774;
      tb[31] = 16'd31435; ts[31] = 16'd2460;
      tb[32] = 16'd31589; ts[32] = 16'd2181;
      tb[33] = 16'd31726; ts[33] = 16'd1932;
      tb[34] = 16'd31846; ts[34] = 16'd1711;
      tb[35] = 16'd31953; ts[35] = 16'd1515;
      tb[36] = 16'd32048; ts[36] = 16'd1341;
      tb[37] = 16'd32132; ts[37] = 16'd1186;
      tb[38] = 16'd32206; ts[38] = 16'd1049;
      tb[39] = 16'd32271; ts[39] = 16'd927;
      tb[40] = 16'd32329; ts[40] = 16'd820;
      tb[41] = 16'd32381; ts[41] = 16'd725;
      tb[42] = 16'd32426; ts[42] = 16'd640;
      tb[43] = 16'd32466; ts[43] = 16'd566;
      tb[44] = 16'd32501; ts[44] = 16'd500;
      tb[45] = 16'd32532; ts[45] = 16'd441;
      tb[46] = 16'd32560; ts[46] = 16'd390;
      tb[47] = 16'd32584; ts[47] = 16'd344;
      tb[48] = 16'd32606; ts[48] = 16'd304;
      tb[49] = 16'd32625; ts[49] = 16'd268;
      tb[50] = 16'd32642; ts[50] = 16'd237;
      tb[51] = 16'd32657; ts[51] = 16'd209;
      tb[52] = 16'd32670; ts[52] = 16'd185;
      tb[53] = 16'd32681; ts[53] = 16'd163;
      tb[54] = 16'd32691; ts[54] = 16'd144;
      tb[55] = 16'd32700; ts[55] = 16'd127;
      tb[56] = 16'd32708; ts[56] = 16'd112;
      tb[57] = 16'd32715; ts[57] = 16'd99;
      tb[58] = 16'd32721; ts[58] = 16'd87;
      tb[59] = 16'd32727; ts[59] = 16'd77;
      tb[60] = 16'd32732; ts[60] = 16'd68;
      tb[61] = 16'd32736; ts[61] = 16'd60;
      tb[62] = 16'd32740; ts[62] = 16'd53;
      tb[63] = 16'd32743; ts[63] = 16'd47;
      tb[64] = 16'd32746; ts[64] = 16'd41;
      tb[65] = 16'd32749; ts[65] = 16'd36;
      tb[66] = 16'd32751; ts[66] = 16'd32;
      tb[67] = 16'd32753; ts[67] = 16'd28;
      tb[68] = 16'd32755; ts[68] = 16'd25;
      tb[69] = 16'd32756; ts[69] = 16'd22;
      tb[70] = 16'd32758; ts[70] = 16'd20;
      tb[71] = 16'd32759; ts[71] = 16'd17;
      tb[72] = 16'd32760; ts[72] = 16'd15;
      tb[73] = 16'd32761; ts[73] = 16'd13;
      tb[74] = 16'd32762; ts[74] = 16'd12;
      tb[75] = 16'd32762; ts[75] = 16'd10;
      tb[76] = 16'd32763; ts[76] = 16'd9;
      tb[77] = 16'd32764; ts[77] = 16'd8;
      tb[78] = 16'd32764; ts[78] = 16'd7;
      tb[79] = 16'd32765; ts[79] = 16'd6;
      tb[80] = 16'd32765; ts[80] = 16'd6;
      tb[81] = 16'd32765; ts[81] = 16'd5;
      tb[82] = 16'd32766; ts[82] = 16'd4;
      tb[83] = 16'd32766; ts[83] = 16'd4;
      tb[84] = 16'd32766; ts[84] = 16'd3;
      tb[85] = 16'd32766; ts[85] = 16'd3;
      tb[86] = 16'd32767; ts[86] = 16'd3;
      tb[87] = 16'd32767; ts[87] = 16'd2;
      tb[88] = 16'd32767; ts[88] = 16'd2;
      tb[89] = 16'd32767; ts[89] = 16'd2;
      tb[90] = 16'd32767; ts[90] = 16'd2;
      tb[91] = 16'd32767; ts[91] = 16'd1;
      tb[92] = 16'd32767; ts[92] = 16'd1;
      tb[93] = 16'd32767; ts[93] = 16'd1;
      tb[94] = 16'd32767; ts[94] = 16'd1;
      tb[95] = 16'd32767; ts[95] = 16'd1;
      tb[96] = 16'd32767; ts[96] = 16'd1;
      tb[97] = 16'd32767; ts[97] = 16'd1;
      tb[98] = 16'd32767; ts[98] = 16'd1;
      tb[99] = 16'd32767; ts[99] = 16'd1;
      tb[100] = 16'd32767; ts[100] = 16'd0;
      tb[101] = 16'd32767; ts[101] = 16'd0;
      tb[102] = 16'd32767; ts[102] = 16'd0;
      tb[103] = 16'd32767; ts[103] = 16'd0;
      tb[104] = 16'd32767; ts[104] = 16'd0;
      tb[105] = 16'd32767; ts[105] = 16'd0;
      tb[106] = 16'd32767; ts[106] = 16'd0;
      tb[107] = 16'd32767; ts[107] = 16'd0;
      tb[108] = 16'd32767; ts[108] = 16'd0;
      tb[109] = 16'd32767; ts[109] = 16'd0;
      tb[110] = 16'd32767; ts[110] = 16'd0;
      tb[111] = 16'd32767; ts[111] = 16'd0;
      tb[112] = 16'd32767; ts[112] = 16'd0;
      tb[113] = 16'd32767; ts[113] = 16'd0;
      tb[114] = 16'd32767; ts[114] = 16'd0;
      tb[115] = 16'd32767; ts[115] = 16'd0;
      tb[116] = 16'd32767; ts[116] = 16'd0;
      tb[117] = 16'd32767; ts[117] = 16'd0;
      tb[118] = 16'd32767; ts[118] = 16'd0;
      tb[119] = 16'd32767; ts[119] = 16'd0;
      tb[120] = 16'd32767; ts[120] = 16'd0;
      tb[121] = 16'd32767; ts[121] = 16'd0;
      tb[122] = 16'd32767; ts[122] = 16'd0;
      tb[123] = 16'd32767; ts[123] = 16'd0;
      tb[124] = 16'd32767; ts[124] = 16'd0;
      tb[125] = 16'd32767; ts[125] = 16'd0;
      tb[126] = 16'd32767; ts[126] = 16'd0;
      tb[127] = 16'd32767; ts[127] = 16'd0;
    end
    wire signed [16:0] x = {a[15], a[15:0]};
    wire signed [16:0] t = b[0] ? ((x + 17'sd1) >>> 1) : x;            // sigmoid: rnd(x >> 1)
    wire [16:0] mag_in = t[16] ? -t : t;                                 // |t| in 17 bits
    wire [16:0] seg = mag_in >> 7;
    wire [6:0] off = mag_in[6:0];
    wire [6:0] idx = seg[6:0];
    wire [31:0] prod = ts[idx] * off;
    wire [31:0] interp = {16'd0, tb[idx]} + ((prod + 32'd1024) >> 11);
    wire [31:0] mag = (seg >= 17'd128) ? 32'd32767 : ((interp > 32'd32767) ? 32'd32767 : interp);
    wire signed [31:0] y = t[16] ? -$signed(mag) : $signed(mag);        // tanh(t), Q0.15
    wire signed [31:0] s = ((y + 32'sd1) >>> 1) + 32'sd16384;
    wire signed [31:0] s_sat = (s > 32'sd32767) ? 32'sd32767 : ((s < -32'sd32768) ? -32'sd32768 : s);
    assign c = b[0] ? s_sat : y;


endmodule //cgrame_op_act16_32b

module cgrame_op_add_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a + b ;


endmodule //cgrame_op_add_32b

module func_32b_multiply_add_U18 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input [31:0] in_a,
  input [31:0] in_b,
  output [31:0] out,
  input [0:0] select
);
  //Wire declarations for instance 'caseStatement' (Module cgrame_caseStatement_2in_0latency_32b)
  wire  caseStatement__CGRA_Clock;
  wire  caseStatement__CGRA_Enable;
  wire  caseStatement__CGRA_Reset;
  wire [31:0] caseStatement__in0;
  wire [31:0] caseStatement__in1;
  wire [31:0] caseStatement__out;
  wire [0:0] caseStatement__select;
  cgrame_caseStatement_2in_0latency_32b #(.contexts(3),.latency(0),.size(32)) caseStatement(
    .CGRA_Clock(caseStatement__CGRA_Clock),
    .CGRA_Enable(caseStatement__CGRA_Enable),
    .CGRA_Reset(caseStatement__CGRA_Reset),
    .in0(caseStatement__in0),
    .in1(caseStatement__in1),
    .out(caseStatement__out),
    .select(caseStatement__select)
  );

  //Wire declarations for instance 'op_add_32b' (Module cgrame_op_add_32b)
  wire [31:0] op_add_32b__a;
  wire [31:0] op_add_32b__b;
  wire [31:0] op_add_32b__c;
  cgrame_op_add_32b #(.contexts(3),.size(32)) op_add_32b(
    .a(op_add_32b__a),
    .b(op_add_32b__b),
    .c(op_add_32b__c)
  );

  //Wire declarations for instance 'op_multiply_32b' (Module cgrame_op_multiply_32b)
  wire [31:0] op_multiply_32b__a;
  wire [31:0] op_multiply_32b__b;
  wire [31:0] op_multiply_32b__c;
  cgrame_op_multiply_32b #(.contexts(3),.size(32)) op_multiply_32b(
    .a(op_multiply_32b__a),
    .b(op_multiply_32b__b),
    .c(op_multiply_32b__c)
  );

  //All the connections
  assign caseStatement__CGRA_Clock = CGRA_Clock;
  assign caseStatement__CGRA_Reset = CGRA_Reset;
  assign caseStatement__CGRA_Enable = CGRA_Enable;
  assign caseStatement__in0[31:0] = op_multiply_32b__c[31:0];
  assign caseStatement__in1[31:0] = op_add_32b__c[31:0];
  assign out[31:0] = caseStatement__out[31:0];
  assign op_multiply_32b__a[31:0] = in_a[31:0];
  assign op_add_32b__a[31:0] = in_a[31:0];
  assign op_multiply_32b__b[31:0] = in_b[31:0];
  assign op_add_32b__b[31:0] = in_b[31:0];
  assign caseStatement__select[0:0] = select[0:0];

endmodule //func_32b_multiply_add_U18

module cgrame_op_and_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a & b;


endmodule //cgrame_op_and_32b

module cgrame_op_cmp_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a == b? 1: 0;


endmodule //cgrame_op_cmp_32b

module cgrame_op_or_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a | b;


endmodule //cgrame_op_or_32b

module cgrame_op_rsat16_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    // rsat16: sat16(rnd(a >> k)) for k = b[4:0] >= 1, sat16(a) for k = 0 (spec 3.1).
    wire [4:0] k = b[4:0];
    wire signed [32:0] ax = $signed({a[31], a});                         // keep every operand signed
    wire signed [32:0] r = (k == 5'd0) ? ax : ((ax + (33'sd1 <<< (k - 5'd1))) >>> k);
    assign c = (r > 33'sd32767) ? 32'sd32767 : ((r < -33'sd32768) ? -32'sd32768 : r[31:0]);


endmodule //cgrame_op_rsat16_32b

module func_32b_act16_rsat16_U16 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input [31:0] in_a,
  input [31:0] in_b,
  output [31:0] out,
  input [0:0] select
);
  //Wire declarations for instance 'caseStatement' (Module cgrame_caseStatement_2in_0latency_32b)
  wire  caseStatement__CGRA_Clock;
  wire  caseStatement__CGRA_Enable;
  wire  caseStatement__CGRA_Reset;
  wire [31:0] caseStatement__in0;
  wire [31:0] caseStatement__in1;
  wire [31:0] caseStatement__out;
  wire [0:0] caseStatement__select;
  cgrame_caseStatement_2in_0latency_32b #(.contexts(3),.latency(0),.size(32)) caseStatement(
    .CGRA_Clock(caseStatement__CGRA_Clock),
    .CGRA_Enable(caseStatement__CGRA_Enable),
    .CGRA_Reset(caseStatement__CGRA_Reset),
    .in0(caseStatement__in0),
    .in1(caseStatement__in1),
    .out(caseStatement__out),
    .select(caseStatement__select)
  );

  //Wire declarations for instance 'op_act16_32b' (Module cgrame_op_act16_32b)
  wire [31:0] op_act16_32b__a;
  wire [31:0] op_act16_32b__b;
  wire [31:0] op_act16_32b__c;
  cgrame_op_act16_32b #(.contexts(3),.size(32)) op_act16_32b(
    .a(op_act16_32b__a),
    .b(op_act16_32b__b),
    .c(op_act16_32b__c)
  );

  //Wire declarations for instance 'op_rsat16_32b' (Module cgrame_op_rsat16_32b)
  wire [31:0] op_rsat16_32b__a;
  wire [31:0] op_rsat16_32b__b;
  wire [31:0] op_rsat16_32b__c;
  cgrame_op_rsat16_32b #(.contexts(3),.size(32)) op_rsat16_32b(
    .a(op_rsat16_32b__a),
    .b(op_rsat16_32b__b),
    .c(op_rsat16_32b__c)
  );

  //All the connections
  assign caseStatement__CGRA_Clock = CGRA_Clock;
  assign caseStatement__CGRA_Reset = CGRA_Reset;
  assign caseStatement__CGRA_Enable = CGRA_Enable;
  assign op_act16_32b__a[31:0] = in_a[31:0];
  assign op_rsat16_32b__a[31:0] = in_a[31:0];
  assign op_act16_32b__b[31:0] = in_b[31:0];
  assign op_rsat16_32b__b[31:0] = in_b[31:0];
  assign caseStatement__select[0:0] = select[0:0];
  assign caseStatement__in1[31:0] = op_rsat16_32b__c[31:0];
  assign out[31:0] = caseStatement__out[31:0];
  assign caseStatement__in0[31:0] = op_act16_32b__c[31:0];

endmodule //func_32b_act16_rsat16_U16

module cgrame_op_shl_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a << b;


endmodule //cgrame_op_shl_32b

module cgrame_op_xor_32b #(parameter contexts=1, parameter size=1) (
  a,
  b,
  c
);
    input [size-1:0] a;
    input [size-1:0] b;
    output [size-1:0] c;
    assign c = a ^ b;


endmodule //cgrame_op_xor_32b

module func_32b_add_sub_multiply_and_or_xor_shl_ashr_lshr_cmp_U9 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input [31:0] in_a,
  input [31:0] in_b,
  output [31:0] out,
  input [3:0] select
);
  //Wire declarations for instance 'caseStatement' (Module cgrame_caseStatement_10in_0latency_32b)
  wire  caseStatement__CGRA_Clock;
  wire  caseStatement__CGRA_Enable;
  wire  caseStatement__CGRA_Reset;
  wire [31:0] caseStatement__in0;
  wire [31:0] caseStatement__in1;
  wire [31:0] caseStatement__in2;
  wire [31:0] caseStatement__in3;
  wire [31:0] caseStatement__in4;
  wire [31:0] caseStatement__in5;
  wire [31:0] caseStatement__in6;
  wire [31:0] caseStatement__in7;
  wire [31:0] caseStatement__in8;
  wire [31:0] caseStatement__in9;
  wire [31:0] caseStatement__out;
  wire [3:0] caseStatement__select;
  cgrame_caseStatement_10in_0latency_32b #(.contexts(3),.latency(0),.size(32)) caseStatement(
    .CGRA_Clock(caseStatement__CGRA_Clock),
    .CGRA_Enable(caseStatement__CGRA_Enable),
    .CGRA_Reset(caseStatement__CGRA_Reset),
    .in0(caseStatement__in0),
    .in1(caseStatement__in1),
    .in2(caseStatement__in2),
    .in3(caseStatement__in3),
    .in4(caseStatement__in4),
    .in5(caseStatement__in5),
    .in6(caseStatement__in6),
    .in7(caseStatement__in7),
    .in8(caseStatement__in8),
    .in9(caseStatement__in9),
    .out(caseStatement__out),
    .select(caseStatement__select)
  );

  //Wire declarations for instance 'op_add_32b' (Module cgrame_op_add_32b)
  wire [31:0] op_add_32b__a;
  wire [31:0] op_add_32b__b;
  wire [31:0] op_add_32b__c;
  cgrame_op_add_32b #(.contexts(3),.size(32)) op_add_32b(
    .a(op_add_32b__a),
    .b(op_add_32b__b),
    .c(op_add_32b__c)
  );

  //Wire declarations for instance 'op_and_32b' (Module cgrame_op_and_32b)
  wire [31:0] op_and_32b__a;
  wire [31:0] op_and_32b__b;
  wire [31:0] op_and_32b__c;
  cgrame_op_and_32b #(.contexts(3),.size(32)) op_and_32b(
    .a(op_and_32b__a),
    .b(op_and_32b__b),
    .c(op_and_32b__c)
  );

  //Wire declarations for instance 'op_ashr_32b' (Module cgrame_op_ashr_32b)
  wire [31:0] op_ashr_32b__a;
  wire [31:0] op_ashr_32b__b;
  wire [31:0] op_ashr_32b__c;
  cgrame_op_ashr_32b #(.contexts(3),.size(32)) op_ashr_32b(
    .a(op_ashr_32b__a),
    .b(op_ashr_32b__b),
    .c(op_ashr_32b__c)
  );

  //Wire declarations for instance 'op_cmp_32b' (Module cgrame_op_cmp_32b)
  wire [31:0] op_cmp_32b__a;
  wire [31:0] op_cmp_32b__b;
  wire [31:0] op_cmp_32b__c;
  cgrame_op_cmp_32b #(.contexts(3),.size(32)) op_cmp_32b(
    .a(op_cmp_32b__a),
    .b(op_cmp_32b__b),
    .c(op_cmp_32b__c)
  );

  //Wire declarations for instance 'op_lshr_32b' (Module cgrame_op_lshr_32b)
  wire [31:0] op_lshr_32b__a;
  wire [31:0] op_lshr_32b__b;
  wire [31:0] op_lshr_32b__c;
  cgrame_op_lshr_32b #(.contexts(3),.size(32)) op_lshr_32b(
    .a(op_lshr_32b__a),
    .b(op_lshr_32b__b),
    .c(op_lshr_32b__c)
  );

  //Wire declarations for instance 'op_multiply_32b' (Module cgrame_op_multiply_32b)
  wire [31:0] op_multiply_32b__a;
  wire [31:0] op_multiply_32b__b;
  wire [31:0] op_multiply_32b__c;
  cgrame_op_multiply_32b #(.contexts(3),.size(32)) op_multiply_32b(
    .a(op_multiply_32b__a),
    .b(op_multiply_32b__b),
    .c(op_multiply_32b__c)
  );

  //Wire declarations for instance 'op_or_32b' (Module cgrame_op_or_32b)
  wire [31:0] op_or_32b__a;
  wire [31:0] op_or_32b__b;
  wire [31:0] op_or_32b__c;
  cgrame_op_or_32b #(.contexts(3),.size(32)) op_or_32b(
    .a(op_or_32b__a),
    .b(op_or_32b__b),
    .c(op_or_32b__c)
  );

  //Wire declarations for instance 'op_shl_32b' (Module cgrame_op_shl_32b)
  wire [31:0] op_shl_32b__a;
  wire [31:0] op_shl_32b__b;
  wire [31:0] op_shl_32b__c;
  cgrame_op_shl_32b #(.contexts(3),.size(32)) op_shl_32b(
    .a(op_shl_32b__a),
    .b(op_shl_32b__b),
    .c(op_shl_32b__c)
  );

  //Wire declarations for instance 'op_sub_32b' (Module cgrame_op_sub_32b)
  wire [31:0] op_sub_32b__a;
  wire [31:0] op_sub_32b__b;
  wire [31:0] op_sub_32b__c;
  cgrame_op_sub_32b #(.contexts(3),.size(32)) op_sub_32b(
    .a(op_sub_32b__a),
    .b(op_sub_32b__b),
    .c(op_sub_32b__c)
  );

  //Wire declarations for instance 'op_xor_32b' (Module cgrame_op_xor_32b)
  wire [31:0] op_xor_32b__a;
  wire [31:0] op_xor_32b__b;
  wire [31:0] op_xor_32b__c;
  cgrame_op_xor_32b #(.contexts(3),.size(32)) op_xor_32b(
    .a(op_xor_32b__a),
    .b(op_xor_32b__b),
    .c(op_xor_32b__c)
  );

  //All the connections
  assign caseStatement__CGRA_Clock = CGRA_Clock;
  assign caseStatement__CGRA_Reset = CGRA_Reset;
  assign caseStatement__CGRA_Enable = CGRA_Enable;
  assign caseStatement__in5[31:0] = op_xor_32b__c[31:0];
  assign caseStatement__in4[31:0] = op_or_32b__c[31:0];
  assign caseStatement__in0[31:0] = op_add_32b__c[31:0];
  assign caseStatement__in2[31:0] = op_multiply_32b__c[31:0];
  assign caseStatement__select[3:0] = select[3:0];
  assign op_add_32b__b[31:0] = in_b[31:0];
  assign op_sub_32b__b[31:0] = in_b[31:0];
  assign op_multiply_32b__b[31:0] = in_b[31:0];
  assign op_and_32b__b[31:0] = in_b[31:0];
  assign op_or_32b__b[31:0] = in_b[31:0];
  assign op_xor_32b__b[31:0] = in_b[31:0];
  assign op_shl_32b__b[31:0] = in_b[31:0];
  assign op_ashr_32b__b[31:0] = in_b[31:0];
  assign op_lshr_32b__b[31:0] = in_b[31:0];
  assign op_cmp_32b__b[31:0] = in_b[31:0];
  assign caseStatement__in3[31:0] = op_and_32b__c[31:0];
  assign op_add_32b__a[31:0] = in_a[31:0];
  assign op_sub_32b__a[31:0] = in_a[31:0];
  assign op_multiply_32b__a[31:0] = in_a[31:0];
  assign op_and_32b__a[31:0] = in_a[31:0];
  assign op_or_32b__a[31:0] = in_a[31:0];
  assign op_xor_32b__a[31:0] = in_a[31:0];
  assign op_shl_32b__a[31:0] = in_a[31:0];
  assign op_ashr_32b__a[31:0] = in_a[31:0];
  assign op_lshr_32b__a[31:0] = in_a[31:0];
  assign op_cmp_32b__a[31:0] = in_a[31:0];
  assign caseStatement__in1[31:0] = op_sub_32b__c[31:0];
  assign caseStatement__in6[31:0] = op_shl_32b__c[31:0];
  assign caseStatement__in7[31:0] = op_ashr_32b__c[31:0];
  assign caseStatement__in8[31:0] = op_lshr_32b__c[31:0];
  assign caseStatement__in9[31:0] = op_cmp_32b__c[31:0];
  assign out[31:0] = caseStatement__out[31:0];

endmodule //func_32b_add_sub_multiply_and_or_xor_shl_ashr_lshr_cmp_U9

module cgrame_register_32b #(parameter contexts=1, parameter size=1) (
  CGRA_Clock,
  CGRA_Reset,
  CGRA_Enable,
  enable,
  in,
  out
);
    input CGRA_Clock;
    input CGRA_Reset;
    input CGRA_Enable;
    input [0:0] enable;
    input [size-1:0] in;
    output reg [size-1:0] out;
    always @(posedge CGRA_Clock, posedge CGRA_Reset)
        if (CGRA_Reset == 1)
            out <= 0;
        else
            if (enable & CGRA_Enable)
                out <= in;

endmodule //cgrame_register_32b

module gru_peNESW_mac_U5 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  input [31:0] inE,
  input [31:0] inN,
  input [31:0] inS,
  input [31:0] inW,
  output [31:0] outE,
  output [31:0] outN,
  output [31:0] outS,
  output [31:0] outW
);
  //Wire declarations for instance 'ALU' (Module func_32b_add_sub_multiply_and_or_xor_shl_ashr_lshr_cmp_U9)
  wire  ALU__CGRA_Clock;
  wire  ALU__CGRA_Enable;
  wire  ALU__CGRA_Reset;
  wire [31:0] ALU__in_a;
  wire [31:0] ALU__in_b;
  wire [31:0] ALU__out;
  wire [3:0] ALU__select;
  func_32b_add_sub_multiply_and_or_xor_shl_ashr_lshr_cmp_U9 ALU(
    .CGRA_Clock(ALU__CGRA_Clock),
    .CGRA_Enable(ALU__CGRA_Enable),
    .CGRA_Reset(ALU__CGRA_Reset),
    .in_a(ALU__in_a),
    .in_b(ALU__in_b),
    .out(ALU__out),
    .select(ALU__select)
  );

  //Wire declarations for instance 'ALUconfig' (Module cgrame_configcell_context_II_3_1_size4)
  wire  ALUconfig__CGRA_Clock;
  wire  ALUconfig__CGRA_Enable;
  wire  ALUconfig__CGRA_Reset;
  wire  ALUconfig__ConfigIn;
  wire  ALUconfig__ConfigOut;
  wire  ALUconfig__Config_Clock;
  wire  ALUconfig__Config_Reset;
  wire [1:0] ALUconfig__Context;
  wire [3:0] ALUconfig__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) ALUconfig(
    .CGRA_Clock(ALUconfig__CGRA_Clock),
    .CGRA_Enable(ALUconfig__CGRA_Enable),
    .CGRA_Reset(ALUconfig__CGRA_Reset),
    .ConfigIn(ALUconfig__ConfigIn),
    .ConfigOut(ALUconfig__ConfigOut),
    .Config_Clock(ALUconfig__Config_Clock),
    .Config_Reset(ALUconfig__Config_Reset),
    .Context(ALUconfig__Context),
    .select(ALUconfig__select)
  );

  //Wire declarations for instance 'MUL' (Module func_32b_multiply_add_U18)
  wire  MUL__CGRA_Clock;
  wire  MUL__CGRA_Enable;
  wire  MUL__CGRA_Reset;
  wire [31:0] MUL__in_a;
  wire [31:0] MUL__in_b;
  wire [31:0] MUL__out;
  wire [0:0] MUL__select;
  func_32b_multiply_add_U18 MUL(
    .CGRA_Clock(MUL__CGRA_Clock),
    .CGRA_Enable(MUL__CGRA_Enable),
    .CGRA_Reset(MUL__CGRA_Reset),
    .in_a(MUL__in_a),
    .in_b(MUL__in_b),
    .out(MUL__out),
    .select(MUL__select)
  );

  //Wire declarations for instance 'MULconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  MULconfig__CGRA_Clock;
  wire  MULconfig__CGRA_Enable;
  wire  MULconfig__CGRA_Reset;
  wire  MULconfig__ConfigIn;
  wire  MULconfig__ConfigOut;
  wire  MULconfig__Config_Clock;
  wire  MULconfig__Config_Reset;
  wire [1:0] MULconfig__Context;
  wire [0:0] MULconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) MULconfig(
    .CGRA_Clock(MULconfig__CGRA_Clock),
    .CGRA_Enable(MULconfig__CGRA_Enable),
    .CGRA_Reset(MULconfig__CGRA_Reset),
    .ConfigIn(MULconfig__ConfigIn),
    .ConfigOut(MULconfig__ConfigOut),
    .Config_Clock(MULconfig__Config_Clock),
    .Config_Reset(MULconfig__Config_Reset),
    .Context(MULconfig__Context),
    .select(MULconfig__select)
  );

  //Wire declarations for instance 'MuxAluAConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  MuxAluAConfig__CGRA_Clock;
  wire  MuxAluAConfig__CGRA_Enable;
  wire  MuxAluAConfig__CGRA_Reset;
  wire  MuxAluAConfig__ConfigIn;
  wire  MuxAluAConfig__ConfigOut;
  wire  MuxAluAConfig__Config_Clock;
  wire  MuxAluAConfig__Config_Reset;
  wire [1:0] MuxAluAConfig__Context;
  wire [0:0] MuxAluAConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) MuxAluAConfig(
    .CGRA_Clock(MuxAluAConfig__CGRA_Clock),
    .CGRA_Enable(MuxAluAConfig__CGRA_Enable),
    .CGRA_Reset(MuxAluAConfig__CGRA_Reset),
    .ConfigIn(MuxAluAConfig__ConfigIn),
    .ConfigOut(MuxAluAConfig__ConfigOut),
    .Config_Clock(MuxAluAConfig__Config_Clock),
    .Config_Reset(MuxAluAConfig__Config_Reset),
    .Context(MuxAluAConfig__Context),
    .select(MuxAluAConfig__select)
  );

  //Wire declarations for instance 'MuxAluBConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  MuxAluBConfig__CGRA_Clock;
  wire  MuxAluBConfig__CGRA_Enable;
  wire  MuxAluBConfig__CGRA_Reset;
  wire  MuxAluBConfig__ConfigIn;
  wire  MuxAluBConfig__ConfigOut;
  wire  MuxAluBConfig__Config_Clock;
  wire  MuxAluBConfig__Config_Reset;
  wire [1:0] MuxAluBConfig__Context;
  wire [0:0] MuxAluBConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) MuxAluBConfig(
    .CGRA_Clock(MuxAluBConfig__CGRA_Clock),
    .CGRA_Enable(MuxAluBConfig__CGRA_Enable),
    .CGRA_Reset(MuxAluBConfig__CGRA_Reset),
    .ConfigIn(MuxAluBConfig__ConfigIn),
    .ConfigOut(MuxAluBConfig__ConfigOut),
    .Config_Clock(MuxAluBConfig__Config_Clock),
    .Config_Reset(MuxAluBConfig__Config_Reset),
    .Context(MuxAluBConfig__Context),
    .select(MuxAluBConfig__select)
  );

  //Wire declarations for instance 'RES' (Module cgrame_register_32b)
  wire  RES__CGRA_Clock;
  wire  RES__CGRA_Enable;
  wire  RES__CGRA_Reset;
  wire [0:0] RES__enable;
  wire [31:0] RES__in;
  wire [31:0] RES__out;
  cgrame_register_32b #(.contexts(3),.size(32)) RES(
    .CGRA_Clock(RES__CGRA_Clock),
    .CGRA_Enable(RES__CGRA_Enable),
    .CGRA_Reset(RES__CGRA_Reset),
    .enable(RES__enable),
    .in(RES__in),
    .out(RES__out)
  );

  //Wire declarations for instance 'RESConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RESConfig__CGRA_Clock;
  wire  RESConfig__CGRA_Enable;
  wire  RESConfig__CGRA_Reset;
  wire  RESConfig__ConfigIn;
  wire  RESConfig__ConfigOut;
  wire  RESConfig__Config_Clock;
  wire  RESConfig__Config_Reset;
  wire [1:0] RESConfig__Context;
  wire [0:0] RESConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RESConfig(
    .CGRA_Clock(RESConfig__CGRA_Clock),
    .CGRA_Enable(RESConfig__CGRA_Enable),
    .CGRA_Reset(RESConfig__CGRA_Reset),
    .ConfigIn(RESConfig__ConfigIn),
    .ConfigOut(RESConfig__ConfigOut),
    .Config_Clock(RESConfig__Config_Clock),
    .Config_Reset(RESConfig__Config_Reset),
    .Context(RESConfig__Context),
    .select(RESConfig__select)
  );

  //Wire declarations for instance 'RegAConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegAConfig__CGRA_Clock;
  wire  RegAConfig__CGRA_Enable;
  wire  RegAConfig__CGRA_Reset;
  wire  RegAConfig__ConfigIn;
  wire  RegAConfig__ConfigOut;
  wire  RegAConfig__Config_Clock;
  wire  RegAConfig__Config_Reset;
  wire [1:0] RegAConfig__Context;
  wire [0:0] RegAConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegAConfig(
    .CGRA_Clock(RegAConfig__CGRA_Clock),
    .CGRA_Enable(RegAConfig__CGRA_Enable),
    .CGRA_Reset(RegAConfig__CGRA_Reset),
    .ConfigIn(RegAConfig__ConfigIn),
    .ConfigOut(RegAConfig__ConfigOut),
    .Config_Clock(RegAConfig__Config_Clock),
    .Config_Reset(RegAConfig__Config_Reset),
    .Context(RegAConfig__Context),
    .select(RegAConfig__select)
  );

  //Wire declarations for instance 'RegBConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegBConfig__CGRA_Clock;
  wire  RegBConfig__CGRA_Enable;
  wire  RegBConfig__CGRA_Reset;
  wire  RegBConfig__ConfigIn;
  wire  RegBConfig__ConfigOut;
  wire  RegBConfig__Config_Clock;
  wire  RegBConfig__Config_Reset;
  wire [1:0] RegBConfig__Context;
  wire [0:0] RegBConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegBConfig(
    .CGRA_Clock(RegBConfig__CGRA_Clock),
    .CGRA_Enable(RegBConfig__CGRA_Enable),
    .CGRA_Reset(RegBConfig__CGRA_Reset),
    .ConfigIn(RegBConfig__ConfigIn),
    .ConfigOut(RegBConfig__ConfigOut),
    .Config_Clock(RegBConfig__Config_Clock),
    .Config_Reset(RegBConfig__Config_Reset),
    .Context(RegBConfig__Context),
    .select(RegBConfig__select)
  );

  //Wire declarations for instance 'RegCConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegCConfig__CGRA_Clock;
  wire  RegCConfig__CGRA_Enable;
  wire  RegCConfig__CGRA_Reset;
  wire  RegCConfig__ConfigIn;
  wire  RegCConfig__ConfigOut;
  wire  RegCConfig__Config_Clock;
  wire  RegCConfig__Config_Reset;
  wire [1:0] RegCConfig__Context;
  wire [0:0] RegCConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegCConfig(
    .CGRA_Clock(RegCConfig__CGRA_Clock),
    .CGRA_Enable(RegCConfig__CGRA_Enable),
    .CGRA_Reset(RegCConfig__CGRA_Reset),
    .ConfigIn(RegCConfig__ConfigIn),
    .ConfigOut(RegCConfig__ConfigOut),
    .Config_Clock(RegCConfig__Config_Clock),
    .Config_Reset(RegCConfig__Config_Reset),
    .Context(RegCConfig__Context),
    .select(RegCConfig__select)
  );

  //Wire declarations for instance 'const_val' (Module const_32b_U11)
  wire  const_val__CGRA_Clock;
  wire  const_val__CGRA_Enable;
  wire  const_val__CGRA_Reset;
  wire  const_val__ConfigIn;
  wire  const_val__ConfigOut;
  wire  const_val__Config_Clock;
  wire  const_val__Config_Reset;
  wire [1:0] const_val__Context;
  wire [31:0] const_val__out;
  const_32b_U11 const_val(
    .CGRA_Clock(const_val__CGRA_Clock),
    .CGRA_Enable(const_val__CGRA_Enable),
    .CGRA_Reset(const_val__CGRA_Reset),
    .ConfigIn(const_val__ConfigIn),
    .ConfigOut(const_val__ConfigOut),
    .Config_Clock(const_val__Config_Clock),
    .Config_Reset(const_val__Config_Reset),
    .Context(const_val__Context),
    .out(const_val__out)
  );

  //Wire declarations for instance 'crossbar' (Module crossbar_8in_7out_32data_size_U19)
  wire  crossbar__CGRA_Clock;
  wire  crossbar__CGRA_Enable;
  wire  crossbar__CGRA_Reset;
  wire  crossbar__ConfigIn;
  wire  crossbar__ConfigOut;
  wire  crossbar__Config_Clock;
  wire  crossbar__Config_Reset;
  wire [1:0] crossbar__Context;
  wire [31:0] crossbar__in0;
  wire [31:0] crossbar__in1;
  wire [31:0] crossbar__in2;
  wire [31:0] crossbar__in3;
  wire [31:0] crossbar__in4;
  wire [31:0] crossbar__in5;
  wire [31:0] crossbar__in6;
  wire [31:0] crossbar__in7;
  wire [31:0] crossbar__out0;
  wire [31:0] crossbar__out1;
  wire [31:0] crossbar__out2;
  wire [31:0] crossbar__out3;
  wire [31:0] crossbar__out4;
  wire [31:0] crossbar__out5;
  wire [31:0] crossbar__out6;
  crossbar_8in_7out_32data_size_U19 crossbar(
    .CGRA_Clock(crossbar__CGRA_Clock),
    .CGRA_Enable(crossbar__CGRA_Enable),
    .CGRA_Reset(crossbar__CGRA_Reset),
    .ConfigIn(crossbar__ConfigIn),
    .ConfigOut(crossbar__ConfigOut),
    .Config_Clock(crossbar__Config_Clock),
    .Config_Reset(crossbar__Config_Reset),
    .Context(crossbar__Context),
    .in0(crossbar__in0),
    .in1(crossbar__in1),
    .in2(crossbar__in2),
    .in3(crossbar__in3),
    .in4(crossbar__in4),
    .in5(crossbar__in5),
    .in6(crossbar__in6),
    .in7(crossbar__in7),
    .out0(crossbar__out0),
    .out1(crossbar__out1),
    .out2(crossbar__out2),
    .out3(crossbar__out3),
    .out4(crossbar__out4),
    .out5(crossbar__out5),
    .out6(crossbar__out6)
  );

  //Wire declarations for instance 'mux_E' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_E__in0;
  wire [31:0] mux_E__in1;
  wire [31:0] mux_E__out;
  wire [0:0] mux_E__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_E(
    .in0(mux_E__in0),
    .in1(mux_E__in1),
    .out(mux_E__out),
    .select(mux_E__select)
  );

  //Wire declarations for instance 'mux_Econfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Econfig__CGRA_Clock;
  wire  mux_Econfig__CGRA_Enable;
  wire  mux_Econfig__CGRA_Reset;
  wire  mux_Econfig__ConfigIn;
  wire  mux_Econfig__ConfigOut;
  wire  mux_Econfig__Config_Clock;
  wire  mux_Econfig__Config_Reset;
  wire [1:0] mux_Econfig__Context;
  wire [0:0] mux_Econfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Econfig(
    .CGRA_Clock(mux_Econfig__CGRA_Clock),
    .CGRA_Enable(mux_Econfig__CGRA_Enable),
    .CGRA_Reset(mux_Econfig__CGRA_Reset),
    .ConfigIn(mux_Econfig__ConfigIn),
    .ConfigOut(mux_Econfig__ConfigOut),
    .Config_Clock(mux_Econfig__Config_Clock),
    .Config_Reset(mux_Econfig__Config_Reset),
    .Context(mux_Econfig__Context),
    .select(mux_Econfig__select)
  );

  //Wire declarations for instance 'mux_N' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_N__in0;
  wire [31:0] mux_N__in1;
  wire [31:0] mux_N__out;
  wire [0:0] mux_N__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_N(
    .in0(mux_N__in0),
    .in1(mux_N__in1),
    .out(mux_N__out),
    .select(mux_N__select)
  );

  //Wire declarations for instance 'mux_Nconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Nconfig__CGRA_Clock;
  wire  mux_Nconfig__CGRA_Enable;
  wire  mux_Nconfig__CGRA_Reset;
  wire  mux_Nconfig__ConfigIn;
  wire  mux_Nconfig__ConfigOut;
  wire  mux_Nconfig__Config_Clock;
  wire  mux_Nconfig__Config_Reset;
  wire [1:0] mux_Nconfig__Context;
  wire [0:0] mux_Nconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Nconfig(
    .CGRA_Clock(mux_Nconfig__CGRA_Clock),
    .CGRA_Enable(mux_Nconfig__CGRA_Enable),
    .CGRA_Reset(mux_Nconfig__CGRA_Reset),
    .ConfigIn(mux_Nconfig__ConfigIn),
    .ConfigOut(mux_Nconfig__ConfigOut),
    .Config_Clock(mux_Nconfig__Config_Clock),
    .Config_Reset(mux_Nconfig__Config_Reset),
    .Context(mux_Nconfig__Context),
    .select(mux_Nconfig__select)
  );

  //Wire declarations for instance 'mux_S' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_S__in0;
  wire [31:0] mux_S__in1;
  wire [31:0] mux_S__out;
  wire [0:0] mux_S__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_S(
    .in0(mux_S__in0),
    .in1(mux_S__in1),
    .out(mux_S__out),
    .select(mux_S__select)
  );

  //Wire declarations for instance 'mux_Sconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Sconfig__CGRA_Clock;
  wire  mux_Sconfig__CGRA_Enable;
  wire  mux_Sconfig__CGRA_Reset;
  wire  mux_Sconfig__ConfigIn;
  wire  mux_Sconfig__ConfigOut;
  wire  mux_Sconfig__Config_Clock;
  wire  mux_Sconfig__Config_Reset;
  wire [1:0] mux_Sconfig__Context;
  wire [0:0] mux_Sconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Sconfig(
    .CGRA_Clock(mux_Sconfig__CGRA_Clock),
    .CGRA_Enable(mux_Sconfig__CGRA_Enable),
    .CGRA_Reset(mux_Sconfig__CGRA_Reset),
    .ConfigIn(mux_Sconfig__ConfigIn),
    .ConfigOut(mux_Sconfig__ConfigOut),
    .Config_Clock(mux_Sconfig__Config_Clock),
    .Config_Reset(mux_Sconfig__Config_Reset),
    .Context(mux_Sconfig__Context),
    .select(mux_Sconfig__select)
  );

  //Wire declarations for instance 'mux_W' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_W__in0;
  wire [31:0] mux_W__in1;
  wire [31:0] mux_W__out;
  wire [0:0] mux_W__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_W(
    .in0(mux_W__in0),
    .in1(mux_W__in1),
    .out(mux_W__out),
    .select(mux_W__select)
  );

  //Wire declarations for instance 'mux_Wconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Wconfig__CGRA_Clock;
  wire  mux_Wconfig__CGRA_Enable;
  wire  mux_Wconfig__CGRA_Reset;
  wire  mux_Wconfig__ConfigIn;
  wire  mux_Wconfig__ConfigOut;
  wire  mux_Wconfig__Config_Clock;
  wire  mux_Wconfig__Config_Reset;
  wire [1:0] mux_Wconfig__Context;
  wire [0:0] mux_Wconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Wconfig(
    .CGRA_Clock(mux_Wconfig__CGRA_Clock),
    .CGRA_Enable(mux_Wconfig__CGRA_Enable),
    .CGRA_Reset(mux_Wconfig__CGRA_Reset),
    .ConfigIn(mux_Wconfig__ConfigIn),
    .ConfigOut(mux_Wconfig__ConfigOut),
    .Config_Clock(mux_Wconfig__Config_Clock),
    .Config_Reset(mux_Wconfig__Config_Reset),
    .Context(mux_Wconfig__Context),
    .select(mux_Wconfig__select)
  );

  //Wire declarations for instance 'mux_alu_a' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_alu_a__in0;
  wire [31:0] mux_alu_a__in1;
  wire [31:0] mux_alu_a__out;
  wire [0:0] mux_alu_a__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_alu_a(
    .in0(mux_alu_a__in0),
    .in1(mux_alu_a__in1),
    .out(mux_alu_a__out),
    .select(mux_alu_a__select)
  );

  //Wire declarations for instance 'mux_alu_b' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_alu_b__in0;
  wire [31:0] mux_alu_b__in1;
  wire [31:0] mux_alu_b__out;
  wire [0:0] mux_alu_b__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_alu_b(
    .in0(mux_alu_b__in0),
    .in1(mux_alu_b__in1),
    .out(mux_alu_b__out),
    .select(mux_alu_b__select)
  );

  //Wire declarations for instance 'regE' (Module cgrame_register_32b)
  wire  regE__CGRA_Clock;
  wire  regE__CGRA_Enable;
  wire  regE__CGRA_Reset;
  wire [0:0] regE__enable;
  wire [31:0] regE__in;
  wire [31:0] regE__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regE(
    .CGRA_Clock(regE__CGRA_Clock),
    .CGRA_Enable(regE__CGRA_Enable),
    .CGRA_Reset(regE__CGRA_Reset),
    .enable(regE__enable),
    .in(regE__in),
    .out(regE__out)
  );

  //Wire declarations for instance 'regEconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regEconfig__CGRA_Clock;
  wire  regEconfig__CGRA_Enable;
  wire  regEconfig__CGRA_Reset;
  wire  regEconfig__ConfigIn;
  wire  regEconfig__ConfigOut;
  wire  regEconfig__Config_Clock;
  wire  regEconfig__Config_Reset;
  wire [1:0] regEconfig__Context;
  wire [0:0] regEconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regEconfig(
    .CGRA_Clock(regEconfig__CGRA_Clock),
    .CGRA_Enable(regEconfig__CGRA_Enable),
    .CGRA_Reset(regEconfig__CGRA_Reset),
    .ConfigIn(regEconfig__ConfigIn),
    .ConfigOut(regEconfig__ConfigOut),
    .Config_Clock(regEconfig__Config_Clock),
    .Config_Reset(regEconfig__Config_Reset),
    .Context(regEconfig__Context),
    .select(regEconfig__select)
  );

  //Wire declarations for instance 'regN' (Module cgrame_register_32b)
  wire  regN__CGRA_Clock;
  wire  regN__CGRA_Enable;
  wire  regN__CGRA_Reset;
  wire [0:0] regN__enable;
  wire [31:0] regN__in;
  wire [31:0] regN__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regN(
    .CGRA_Clock(regN__CGRA_Clock),
    .CGRA_Enable(regN__CGRA_Enable),
    .CGRA_Reset(regN__CGRA_Reset),
    .enable(regN__enable),
    .in(regN__in),
    .out(regN__out)
  );

  //Wire declarations for instance 'regNconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regNconfig__CGRA_Clock;
  wire  regNconfig__CGRA_Enable;
  wire  regNconfig__CGRA_Reset;
  wire  regNconfig__ConfigIn;
  wire  regNconfig__ConfigOut;
  wire  regNconfig__Config_Clock;
  wire  regNconfig__Config_Reset;
  wire [1:0] regNconfig__Context;
  wire [0:0] regNconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regNconfig(
    .CGRA_Clock(regNconfig__CGRA_Clock),
    .CGRA_Enable(regNconfig__CGRA_Enable),
    .CGRA_Reset(regNconfig__CGRA_Reset),
    .ConfigIn(regNconfig__ConfigIn),
    .ConfigOut(regNconfig__ConfigOut),
    .Config_Clock(regNconfig__Config_Clock),
    .Config_Reset(regNconfig__Config_Reset),
    .Context(regNconfig__Context),
    .select(regNconfig__select)
  );

  //Wire declarations for instance 'regS' (Module cgrame_register_32b)
  wire  regS__CGRA_Clock;
  wire  regS__CGRA_Enable;
  wire  regS__CGRA_Reset;
  wire [0:0] regS__enable;
  wire [31:0] regS__in;
  wire [31:0] regS__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regS(
    .CGRA_Clock(regS__CGRA_Clock),
    .CGRA_Enable(regS__CGRA_Enable),
    .CGRA_Reset(regS__CGRA_Reset),
    .enable(regS__enable),
    .in(regS__in),
    .out(regS__out)
  );

  //Wire declarations for instance 'regSconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regSconfig__CGRA_Clock;
  wire  regSconfig__CGRA_Enable;
  wire  regSconfig__CGRA_Reset;
  wire  regSconfig__ConfigIn;
  wire  regSconfig__ConfigOut;
  wire  regSconfig__Config_Clock;
  wire  regSconfig__Config_Reset;
  wire [1:0] regSconfig__Context;
  wire [0:0] regSconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regSconfig(
    .CGRA_Clock(regSconfig__CGRA_Clock),
    .CGRA_Enable(regSconfig__CGRA_Enable),
    .CGRA_Reset(regSconfig__CGRA_Reset),
    .ConfigIn(regSconfig__ConfigIn),
    .ConfigOut(regSconfig__ConfigOut),
    .Config_Clock(regSconfig__Config_Clock),
    .Config_Reset(regSconfig__Config_Reset),
    .Context(regSconfig__Context),
    .select(regSconfig__select)
  );

  //Wire declarations for instance 'regW' (Module cgrame_register_32b)
  wire  regW__CGRA_Clock;
  wire  regW__CGRA_Enable;
  wire  regW__CGRA_Reset;
  wire [0:0] regW__enable;
  wire [31:0] regW__in;
  wire [31:0] regW__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regW(
    .CGRA_Clock(regW__CGRA_Clock),
    .CGRA_Enable(regW__CGRA_Enable),
    .CGRA_Reset(regW__CGRA_Reset),
    .enable(regW__enable),
    .in(regW__in),
    .out(regW__out)
  );

  //Wire declarations for instance 'regWconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regWconfig__CGRA_Clock;
  wire  regWconfig__CGRA_Enable;
  wire  regWconfig__CGRA_Reset;
  wire  regWconfig__ConfigIn;
  wire  regWconfig__ConfigOut;
  wire  regWconfig__Config_Clock;
  wire  regWconfig__Config_Reset;
  wire [1:0] regWconfig__Context;
  wire [0:0] regWconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regWconfig(
    .CGRA_Clock(regWconfig__CGRA_Clock),
    .CGRA_Enable(regWconfig__CGRA_Enable),
    .CGRA_Reset(regWconfig__CGRA_Reset),
    .ConfigIn(regWconfig__ConfigIn),
    .ConfigOut(regWconfig__ConfigOut),
    .Config_Clock(regWconfig__Config_Clock),
    .Config_Reset(regWconfig__Config_Reset),
    .Context(regWconfig__Context),
    .select(regWconfig__select)
  );

  //Wire declarations for instance 'rega' (Module cgrame_register_32b)
  wire  rega__CGRA_Clock;
  wire  rega__CGRA_Enable;
  wire  rega__CGRA_Reset;
  wire [0:0] rega__enable;
  wire [31:0] rega__in;
  wire [31:0] rega__out;
  cgrame_register_32b #(.contexts(3),.size(32)) rega(
    .CGRA_Clock(rega__CGRA_Clock),
    .CGRA_Enable(rega__CGRA_Enable),
    .CGRA_Reset(rega__CGRA_Reset),
    .enable(rega__enable),
    .in(rega__in),
    .out(rega__out)
  );

  //Wire declarations for instance 'regb' (Module cgrame_register_32b)
  wire  regb__CGRA_Clock;
  wire  regb__CGRA_Enable;
  wire  regb__CGRA_Reset;
  wire [0:0] regb__enable;
  wire [31:0] regb__in;
  wire [31:0] regb__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regb(
    .CGRA_Clock(regb__CGRA_Clock),
    .CGRA_Enable(regb__CGRA_Enable),
    .CGRA_Reset(regb__CGRA_Reset),
    .enable(regb__enable),
    .in(regb__in),
    .out(regb__out)
  );

  //Wire declarations for instance 'regc' (Module cgrame_register_32b)
  wire  regc__CGRA_Clock;
  wire  regc__CGRA_Enable;
  wire  regc__CGRA_Reset;
  wire [0:0] regc__enable;
  wire [31:0] regc__in;
  wire [31:0] regc__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regc(
    .CGRA_Clock(regc__CGRA_Clock),
    .CGRA_Enable(regc__CGRA_Enable),
    .CGRA_Reset(regc__CGRA_Reset),
    .enable(regc__enable),
    .in(regc__in),
    .out(regc__out)
  );

  //All the connections
  assign ALU__CGRA_Clock = CGRA_Clock;
  assign MUL__CGRA_Clock = CGRA_Clock;
  assign RES__CGRA_Clock = CGRA_Clock;
  assign const_val__CGRA_Clock = CGRA_Clock;
  assign crossbar__CGRA_Clock = CGRA_Clock;
  assign regE__CGRA_Clock = CGRA_Clock;
  assign regN__CGRA_Clock = CGRA_Clock;
  assign regS__CGRA_Clock = CGRA_Clock;
  assign regW__CGRA_Clock = CGRA_Clock;
  assign rega__CGRA_Clock = CGRA_Clock;
  assign regb__CGRA_Clock = CGRA_Clock;
  assign regc__CGRA_Clock = CGRA_Clock;
  assign ALUconfig__CGRA_Clock = CGRA_Clock;
  assign MULconfig__CGRA_Clock = CGRA_Clock;
  assign MuxAluAConfig__CGRA_Clock = CGRA_Clock;
  assign MuxAluBConfig__CGRA_Clock = CGRA_Clock;
  assign RESConfig__CGRA_Clock = CGRA_Clock;
  assign RegAConfig__CGRA_Clock = CGRA_Clock;
  assign RegBConfig__CGRA_Clock = CGRA_Clock;
  assign RegCConfig__CGRA_Clock = CGRA_Clock;
  assign mux_Econfig__CGRA_Clock = CGRA_Clock;
  assign mux_Nconfig__CGRA_Clock = CGRA_Clock;
  assign mux_Sconfig__CGRA_Clock = CGRA_Clock;
  assign mux_Wconfig__CGRA_Clock = CGRA_Clock;
  assign regEconfig__CGRA_Clock = CGRA_Clock;
  assign regNconfig__CGRA_Clock = CGRA_Clock;
  assign regSconfig__CGRA_Clock = CGRA_Clock;
  assign regWconfig__CGRA_Clock = CGRA_Clock;
  assign ALU__CGRA_Reset = CGRA_Reset;
  assign MUL__CGRA_Reset = CGRA_Reset;
  assign RES__CGRA_Reset = CGRA_Reset;
  assign const_val__CGRA_Reset = CGRA_Reset;
  assign crossbar__CGRA_Reset = CGRA_Reset;
  assign regE__CGRA_Reset = CGRA_Reset;
  assign regN__CGRA_Reset = CGRA_Reset;
  assign regS__CGRA_Reset = CGRA_Reset;
  assign regW__CGRA_Reset = CGRA_Reset;
  assign rega__CGRA_Reset = CGRA_Reset;
  assign regb__CGRA_Reset = CGRA_Reset;
  assign regc__CGRA_Reset = CGRA_Reset;
  assign ALUconfig__CGRA_Reset = CGRA_Reset;
  assign MULconfig__CGRA_Reset = CGRA_Reset;
  assign MuxAluAConfig__CGRA_Reset = CGRA_Reset;
  assign MuxAluBConfig__CGRA_Reset = CGRA_Reset;
  assign RESConfig__CGRA_Reset = CGRA_Reset;
  assign RegAConfig__CGRA_Reset = CGRA_Reset;
  assign RegBConfig__CGRA_Reset = CGRA_Reset;
  assign RegCConfig__CGRA_Reset = CGRA_Reset;
  assign mux_Econfig__CGRA_Reset = CGRA_Reset;
  assign mux_Nconfig__CGRA_Reset = CGRA_Reset;
  assign mux_Sconfig__CGRA_Reset = CGRA_Reset;
  assign mux_Wconfig__CGRA_Reset = CGRA_Reset;
  assign regEconfig__CGRA_Reset = CGRA_Reset;
  assign regNconfig__CGRA_Reset = CGRA_Reset;
  assign regSconfig__CGRA_Reset = CGRA_Reset;
  assign regWconfig__CGRA_Reset = CGRA_Reset;
  assign ALU__CGRA_Enable = CGRA_Enable;
  assign MUL__CGRA_Enable = CGRA_Enable;
  assign RES__CGRA_Enable = CGRA_Enable;
  assign const_val__CGRA_Enable = CGRA_Enable;
  assign crossbar__CGRA_Enable = CGRA_Enable;
  assign regE__CGRA_Enable = CGRA_Enable;
  assign regN__CGRA_Enable = CGRA_Enable;
  assign regS__CGRA_Enable = CGRA_Enable;
  assign regW__CGRA_Enable = CGRA_Enable;
  assign rega__CGRA_Enable = CGRA_Enable;
  assign regb__CGRA_Enable = CGRA_Enable;
  assign regc__CGRA_Enable = CGRA_Enable;
  assign ALUconfig__CGRA_Enable = CGRA_Enable;
  assign MULconfig__CGRA_Enable = CGRA_Enable;
  assign MuxAluAConfig__CGRA_Enable = CGRA_Enable;
  assign MuxAluBConfig__CGRA_Enable = CGRA_Enable;
  assign RESConfig__CGRA_Enable = CGRA_Enable;
  assign RegAConfig__CGRA_Enable = CGRA_Enable;
  assign RegBConfig__CGRA_Enable = CGRA_Enable;
  assign RegCConfig__CGRA_Enable = CGRA_Enable;
  assign mux_Econfig__CGRA_Enable = CGRA_Enable;
  assign mux_Nconfig__CGRA_Enable = CGRA_Enable;
  assign mux_Sconfig__CGRA_Enable = CGRA_Enable;
  assign mux_Wconfig__CGRA_Enable = CGRA_Enable;
  assign regEconfig__CGRA_Enable = CGRA_Enable;
  assign regNconfig__CGRA_Enable = CGRA_Enable;
  assign regSconfig__CGRA_Enable = CGRA_Enable;
  assign regWconfig__CGRA_Enable = CGRA_Enable;
  assign const_val__Config_Clock = Config_Clock;
  assign crossbar__Config_Clock = Config_Clock;
  assign ALUconfig__Config_Clock = Config_Clock;
  assign MULconfig__Config_Clock = Config_Clock;
  assign MuxAluAConfig__Config_Clock = Config_Clock;
  assign MuxAluBConfig__Config_Clock = Config_Clock;
  assign RESConfig__Config_Clock = Config_Clock;
  assign RegAConfig__Config_Clock = Config_Clock;
  assign RegBConfig__Config_Clock = Config_Clock;
  assign RegCConfig__Config_Clock = Config_Clock;
  assign mux_Econfig__Config_Clock = Config_Clock;
  assign mux_Nconfig__Config_Clock = Config_Clock;
  assign mux_Sconfig__Config_Clock = Config_Clock;
  assign mux_Wconfig__Config_Clock = Config_Clock;
  assign regEconfig__Config_Clock = Config_Clock;
  assign regNconfig__Config_Clock = Config_Clock;
  assign regSconfig__Config_Clock = Config_Clock;
  assign regWconfig__Config_Clock = Config_Clock;
  assign const_val__Config_Reset = Config_Reset;
  assign crossbar__Config_Reset = Config_Reset;
  assign ALUconfig__Config_Reset = Config_Reset;
  assign MULconfig__Config_Reset = Config_Reset;
  assign MuxAluAConfig__Config_Reset = Config_Reset;
  assign MuxAluBConfig__Config_Reset = Config_Reset;
  assign RESConfig__Config_Reset = Config_Reset;
  assign RegAConfig__Config_Reset = Config_Reset;
  assign RegBConfig__Config_Reset = Config_Reset;
  assign RegCConfig__Config_Reset = Config_Reset;
  assign mux_Econfig__Config_Reset = Config_Reset;
  assign mux_Nconfig__Config_Reset = Config_Reset;
  assign mux_Sconfig__Config_Reset = Config_Reset;
  assign mux_Wconfig__Config_Reset = Config_Reset;
  assign regEconfig__Config_Reset = Config_Reset;
  assign regNconfig__Config_Reset = Config_Reset;
  assign regSconfig__Config_Reset = Config_Reset;
  assign regWconfig__Config_Reset = Config_Reset;
  assign crossbar__in4[31:0] = ALU__out[31:0];
  assign RES__in[31:0] = ALU__out[31:0];
  assign crossbar__in3[31:0] = mux_W__out[31:0];
  assign crossbar__in7[31:0] = MUL__out[31:0];
  assign mux_alu_a__in1[31:0] = MUL__out[31:0];
  assign crossbar__in2[31:0] = mux_S__out[31:0];
  assign mux_alu_b__in1[31:0] = regc__out[31:0];
  assign regW__in[31:0] = inW[31:0];
  assign mux_W__in0[31:0] = inW[31:0];
  assign regS__in[31:0] = inS[31:0];
  assign mux_S__in0[31:0] = inS[31:0];
  assign mux_W__in1[31:0] = regW__out[31:0];
  assign outN[31:0] = crossbar__out0[31:0];
  assign outE[31:0] = crossbar__out1[31:0];
  assign outS[31:0] = crossbar__out2[31:0];
  assign outW[31:0] = crossbar__out3[31:0];
  assign rega__in[31:0] = crossbar__out4[31:0];
  assign regb__in[31:0] = crossbar__out5[31:0];
  assign regc__in[31:0] = crossbar__out6[31:0];
  assign crossbar__in5[31:0] = RES__out[31:0];
  assign MUL__in_a[31:0] = rega__out[31:0];
  assign mux_alu_a__in0[31:0] = rega__out[31:0];
  assign MUL__in_b[31:0] = regb__out[31:0];
  assign mux_alu_b__in0[31:0] = regb__out[31:0];
  assign crossbar__in6[31:0] = const_val__out[31:0];
  assign mux_N__in1[31:0] = regN__out[31:0];
  assign crossbar__in0[31:0] = mux_N__out[31:0];
  assign regN__in[31:0] = inN[31:0];
  assign mux_N__in0[31:0] = inN[31:0];
  assign mux_E__in1[31:0] = regE__out[31:0];
  assign crossbar__in1[31:0] = mux_E__out[31:0];
  assign regE__in[31:0] = inE[31:0];
  assign mux_E__in0[31:0] = inE[31:0];
  assign mux_S__in1[31:0] = regS__out[31:0];
  assign ALU__in_a[31:0] = mux_alu_a__out[31:0];
  assign ALU__in_b[31:0] = mux_alu_b__out[31:0];
  assign ALUconfig__Context[1:0] = Context[1:0];
  assign RegAConfig__Context[1:0] = Context[1:0];
  assign RegBConfig__Context[1:0] = Context[1:0];
  assign RESConfig__Context[1:0] = Context[1:0];
  assign regNconfig__Context[1:0] = Context[1:0];
  assign mux_Nconfig__Context[1:0] = Context[1:0];
  assign regEconfig__Context[1:0] = Context[1:0];
  assign mux_Econfig__Context[1:0] = Context[1:0];
  assign regSconfig__Context[1:0] = Context[1:0];
  assign mux_Sconfig__Context[1:0] = Context[1:0];
  assign regWconfig__Context[1:0] = Context[1:0];
  assign mux_Wconfig__Context[1:0] = Context[1:0];
  assign RegCConfig__Context[1:0] = Context[1:0];
  assign MuxAluAConfig__Context[1:0] = Context[1:0];
  assign MuxAluBConfig__Context[1:0] = Context[1:0];
  assign MULconfig__Context[1:0] = Context[1:0];
  assign crossbar__Context[1:0] = Context[1:0];
  assign const_val__Context[1:0] = Context[1:0];
  assign ALU__select[3:0] = ALUconfig__select[3:0];
  assign MUL__select[0:0] = MULconfig__select[0:0];
  assign mux_alu_a__select[0:0] = MuxAluAConfig__select[0:0];
  assign mux_alu_b__select[0:0] = MuxAluBConfig__select[0:0];
  assign RES__enable[0:0] = RESConfig__select[0:0];
  assign rega__enable[0:0] = RegAConfig__select[0:0];
  assign regb__enable[0:0] = RegBConfig__select[0:0];
  assign regc__enable[0:0] = RegCConfig__select[0:0];
  assign mux_E__select[0:0] = mux_Econfig__select[0:0];
  assign mux_N__select[0:0] = mux_Nconfig__select[0:0];
  assign mux_S__select[0:0] = mux_Sconfig__select[0:0];
  assign mux_W__select[0:0] = mux_Wconfig__select[0:0];
  assign regE__enable[0:0] = regEconfig__select[0:0];
  assign regN__enable[0:0] = regNconfig__select[0:0];
  assign regS__enable[0:0] = regSconfig__select[0:0];
  assign regW__enable[0:0] = regWconfig__select[0:0];
  assign ALUconfig__ConfigIn = ConfigIn;
  assign MULconfig__ConfigIn = ALUconfig__ConfigOut;
  assign MuxAluAConfig__ConfigIn = MULconfig__ConfigOut;
  assign MuxAluBConfig__ConfigIn = MuxAluAConfig__ConfigOut;
  assign RESConfig__ConfigIn = MuxAluBConfig__ConfigOut;
  assign RegAConfig__ConfigIn = RESConfig__ConfigOut;
  assign RegBConfig__ConfigIn = RegAConfig__ConfigOut;
  assign RegCConfig__ConfigIn = RegBConfig__ConfigOut;
  assign mux_Econfig__ConfigIn = RegCConfig__ConfigOut;
  assign mux_Nconfig__ConfigIn = mux_Econfig__ConfigOut;
  assign mux_Sconfig__ConfigIn = mux_Nconfig__ConfigOut;
  assign mux_Wconfig__ConfigIn = mux_Sconfig__ConfigOut;
  assign regEconfig__ConfigIn = mux_Wconfig__ConfigOut;
  assign regNconfig__ConfigIn = regEconfig__ConfigOut;
  assign regSconfig__ConfigIn = regNconfig__ConfigOut;
  assign regWconfig__ConfigIn = regSconfig__ConfigOut;
  assign const_val__ConfigIn = regWconfig__ConfigOut;
  assign crossbar__ConfigIn = const_val__ConfigOut;
  assign ConfigOut = crossbar__ConfigOut;

endmodule //gru_peNESW_mac_U5

module gru_peNESW_act_U7 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  input [31:0] inE,
  input [31:0] inN,
  input [31:0] inS,
  input [31:0] inW,
  output [31:0] outE,
  output [31:0] outN,
  output [31:0] outS,
  output [31:0] outW
);
  //Wire declarations for instance 'ACT' (Module func_32b_act16_rsat16_U16)
  wire  ACT__CGRA_Clock;
  wire  ACT__CGRA_Enable;
  wire  ACT__CGRA_Reset;
  wire [31:0] ACT__in_a;
  wire [31:0] ACT__in_b;
  wire [31:0] ACT__out;
  wire [0:0] ACT__select;
  func_32b_act16_rsat16_U16 ACT(
    .CGRA_Clock(ACT__CGRA_Clock),
    .CGRA_Enable(ACT__CGRA_Enable),
    .CGRA_Reset(ACT__CGRA_Reset),
    .in_a(ACT__in_a),
    .in_b(ACT__in_b),
    .out(ACT__out),
    .select(ACT__select)
  );

  //Wire declarations for instance 'ACTconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  ACTconfig__CGRA_Clock;
  wire  ACTconfig__CGRA_Enable;
  wire  ACTconfig__CGRA_Reset;
  wire  ACTconfig__ConfigIn;
  wire  ACTconfig__ConfigOut;
  wire  ACTconfig__Config_Clock;
  wire  ACTconfig__Config_Reset;
  wire [1:0] ACTconfig__Context;
  wire [0:0] ACTconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) ACTconfig(
    .CGRA_Clock(ACTconfig__CGRA_Clock),
    .CGRA_Enable(ACTconfig__CGRA_Enable),
    .CGRA_Reset(ACTconfig__CGRA_Reset),
    .ConfigIn(ACTconfig__ConfigIn),
    .ConfigOut(ACTconfig__ConfigOut),
    .Config_Clock(ACTconfig__Config_Clock),
    .Config_Reset(ACTconfig__Config_Reset),
    .Context(ACTconfig__Context),
    .select(ACTconfig__select)
  );

  //Wire declarations for instance 'ALU' (Module func_32b_add_sub_multiply_and_or_xor_shl_ashr_lshr_cmp_U9)
  wire  ALU__CGRA_Clock;
  wire  ALU__CGRA_Enable;
  wire  ALU__CGRA_Reset;
  wire [31:0] ALU__in_a;
  wire [31:0] ALU__in_b;
  wire [31:0] ALU__out;
  wire [3:0] ALU__select;
  func_32b_add_sub_multiply_and_or_xor_shl_ashr_lshr_cmp_U9 ALU(
    .CGRA_Clock(ALU__CGRA_Clock),
    .CGRA_Enable(ALU__CGRA_Enable),
    .CGRA_Reset(ALU__CGRA_Reset),
    .in_a(ALU__in_a),
    .in_b(ALU__in_b),
    .out(ALU__out),
    .select(ALU__select)
  );

  //Wire declarations for instance 'ALUconfig' (Module cgrame_configcell_context_II_3_1_size4)
  wire  ALUconfig__CGRA_Clock;
  wire  ALUconfig__CGRA_Enable;
  wire  ALUconfig__CGRA_Reset;
  wire  ALUconfig__ConfigIn;
  wire  ALUconfig__ConfigOut;
  wire  ALUconfig__Config_Clock;
  wire  ALUconfig__Config_Reset;
  wire [1:0] ALUconfig__Context;
  wire [3:0] ALUconfig__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) ALUconfig(
    .CGRA_Clock(ALUconfig__CGRA_Clock),
    .CGRA_Enable(ALUconfig__CGRA_Enable),
    .CGRA_Reset(ALUconfig__CGRA_Reset),
    .ConfigIn(ALUconfig__ConfigIn),
    .ConfigOut(ALUconfig__ConfigOut),
    .Config_Clock(ALUconfig__Config_Clock),
    .Config_Reset(ALUconfig__Config_Reset),
    .Context(ALUconfig__Context),
    .select(ALUconfig__select)
  );

  //Wire declarations for instance 'RES' (Module cgrame_register_32b)
  wire  RES__CGRA_Clock;
  wire  RES__CGRA_Enable;
  wire  RES__CGRA_Reset;
  wire [0:0] RES__enable;
  wire [31:0] RES__in;
  wire [31:0] RES__out;
  cgrame_register_32b #(.contexts(3),.size(32)) RES(
    .CGRA_Clock(RES__CGRA_Clock),
    .CGRA_Enable(RES__CGRA_Enable),
    .CGRA_Reset(RES__CGRA_Reset),
    .enable(RES__enable),
    .in(RES__in),
    .out(RES__out)
  );

  //Wire declarations for instance 'RESA' (Module cgrame_register_32b)
  wire  RESA__CGRA_Clock;
  wire  RESA__CGRA_Enable;
  wire  RESA__CGRA_Reset;
  wire [0:0] RESA__enable;
  wire [31:0] RESA__in;
  wire [31:0] RESA__out;
  cgrame_register_32b #(.contexts(3),.size(32)) RESA(
    .CGRA_Clock(RESA__CGRA_Clock),
    .CGRA_Enable(RESA__CGRA_Enable),
    .CGRA_Reset(RESA__CGRA_Reset),
    .enable(RESA__enable),
    .in(RESA__in),
    .out(RESA__out)
  );

  //Wire declarations for instance 'RESAConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RESAConfig__CGRA_Clock;
  wire  RESAConfig__CGRA_Enable;
  wire  RESAConfig__CGRA_Reset;
  wire  RESAConfig__ConfigIn;
  wire  RESAConfig__ConfigOut;
  wire  RESAConfig__Config_Clock;
  wire  RESAConfig__Config_Reset;
  wire [1:0] RESAConfig__Context;
  wire [0:0] RESAConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RESAConfig(
    .CGRA_Clock(RESAConfig__CGRA_Clock),
    .CGRA_Enable(RESAConfig__CGRA_Enable),
    .CGRA_Reset(RESAConfig__CGRA_Reset),
    .ConfigIn(RESAConfig__ConfigIn),
    .ConfigOut(RESAConfig__ConfigOut),
    .Config_Clock(RESAConfig__Config_Clock),
    .Config_Reset(RESAConfig__Config_Reset),
    .Context(RESAConfig__Context),
    .select(RESAConfig__select)
  );

  //Wire declarations for instance 'RESConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RESConfig__CGRA_Clock;
  wire  RESConfig__CGRA_Enable;
  wire  RESConfig__CGRA_Reset;
  wire  RESConfig__ConfigIn;
  wire  RESConfig__ConfigOut;
  wire  RESConfig__Config_Clock;
  wire  RESConfig__Config_Reset;
  wire [1:0] RESConfig__Context;
  wire [0:0] RESConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RESConfig(
    .CGRA_Clock(RESConfig__CGRA_Clock),
    .CGRA_Enable(RESConfig__CGRA_Enable),
    .CGRA_Reset(RESConfig__CGRA_Reset),
    .ConfigIn(RESConfig__ConfigIn),
    .ConfigOut(RESConfig__ConfigOut),
    .Config_Clock(RESConfig__Config_Clock),
    .Config_Reset(RESConfig__Config_Reset),
    .Context(RESConfig__Context),
    .select(RESConfig__select)
  );

  //Wire declarations for instance 'RegAConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegAConfig__CGRA_Clock;
  wire  RegAConfig__CGRA_Enable;
  wire  RegAConfig__CGRA_Reset;
  wire  RegAConfig__ConfigIn;
  wire  RegAConfig__ConfigOut;
  wire  RegAConfig__Config_Clock;
  wire  RegAConfig__Config_Reset;
  wire [1:0] RegAConfig__Context;
  wire [0:0] RegAConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegAConfig(
    .CGRA_Clock(RegAConfig__CGRA_Clock),
    .CGRA_Enable(RegAConfig__CGRA_Enable),
    .CGRA_Reset(RegAConfig__CGRA_Reset),
    .ConfigIn(RegAConfig__ConfigIn),
    .ConfigOut(RegAConfig__ConfigOut),
    .Config_Clock(RegAConfig__Config_Clock),
    .Config_Reset(RegAConfig__Config_Reset),
    .Context(RegAConfig__Context),
    .select(RegAConfig__select)
  );

  //Wire declarations for instance 'RegBConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegBConfig__CGRA_Clock;
  wire  RegBConfig__CGRA_Enable;
  wire  RegBConfig__CGRA_Reset;
  wire  RegBConfig__ConfigIn;
  wire  RegBConfig__ConfigOut;
  wire  RegBConfig__Config_Clock;
  wire  RegBConfig__Config_Reset;
  wire [1:0] RegBConfig__Context;
  wire [0:0] RegBConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegBConfig(
    .CGRA_Clock(RegBConfig__CGRA_Clock),
    .CGRA_Enable(RegBConfig__CGRA_Enable),
    .CGRA_Reset(RegBConfig__CGRA_Reset),
    .ConfigIn(RegBConfig__ConfigIn),
    .ConfigOut(RegBConfig__ConfigOut),
    .Config_Clock(RegBConfig__Config_Clock),
    .Config_Reset(RegBConfig__Config_Reset),
    .Context(RegBConfig__Context),
    .select(RegBConfig__select)
  );

  //Wire declarations for instance 'const_val' (Module const_32b_U11)
  wire  const_val__CGRA_Clock;
  wire  const_val__CGRA_Enable;
  wire  const_val__CGRA_Reset;
  wire  const_val__ConfigIn;
  wire  const_val__ConfigOut;
  wire  const_val__Config_Clock;
  wire  const_val__Config_Reset;
  wire [1:0] const_val__Context;
  wire [31:0] const_val__out;
  const_32b_U11 const_val(
    .CGRA_Clock(const_val__CGRA_Clock),
    .CGRA_Enable(const_val__CGRA_Enable),
    .CGRA_Reset(const_val__CGRA_Reset),
    .ConfigIn(const_val__ConfigIn),
    .ConfigOut(const_val__ConfigOut),
    .Config_Clock(const_val__Config_Clock),
    .Config_Reset(const_val__Config_Reset),
    .Context(const_val__Context),
    .out(const_val__out)
  );

  //Wire declarations for instance 'crossbar' (Module crossbar_9in_6out_32data_size_U17)
  wire  crossbar__CGRA_Clock;
  wire  crossbar__CGRA_Enable;
  wire  crossbar__CGRA_Reset;
  wire  crossbar__ConfigIn;
  wire  crossbar__ConfigOut;
  wire  crossbar__Config_Clock;
  wire  crossbar__Config_Reset;
  wire [1:0] crossbar__Context;
  wire [31:0] crossbar__in0;
  wire [31:0] crossbar__in1;
  wire [31:0] crossbar__in2;
  wire [31:0] crossbar__in3;
  wire [31:0] crossbar__in4;
  wire [31:0] crossbar__in5;
  wire [31:0] crossbar__in6;
  wire [31:0] crossbar__in7;
  wire [31:0] crossbar__in8;
  wire [31:0] crossbar__out0;
  wire [31:0] crossbar__out1;
  wire [31:0] crossbar__out2;
  wire [31:0] crossbar__out3;
  wire [31:0] crossbar__out4;
  wire [31:0] crossbar__out5;
  crossbar_9in_6out_32data_size_U17 crossbar(
    .CGRA_Clock(crossbar__CGRA_Clock),
    .CGRA_Enable(crossbar__CGRA_Enable),
    .CGRA_Reset(crossbar__CGRA_Reset),
    .ConfigIn(crossbar__ConfigIn),
    .ConfigOut(crossbar__ConfigOut),
    .Config_Clock(crossbar__Config_Clock),
    .Config_Reset(crossbar__Config_Reset),
    .Context(crossbar__Context),
    .in0(crossbar__in0),
    .in1(crossbar__in1),
    .in2(crossbar__in2),
    .in3(crossbar__in3),
    .in4(crossbar__in4),
    .in5(crossbar__in5),
    .in6(crossbar__in6),
    .in7(crossbar__in7),
    .in8(crossbar__in8),
    .out0(crossbar__out0),
    .out1(crossbar__out1),
    .out2(crossbar__out2),
    .out3(crossbar__out3),
    .out4(crossbar__out4),
    .out5(crossbar__out5)
  );

  //Wire declarations for instance 'mux_E' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_E__in0;
  wire [31:0] mux_E__in1;
  wire [31:0] mux_E__out;
  wire [0:0] mux_E__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_E(
    .in0(mux_E__in0),
    .in1(mux_E__in1),
    .out(mux_E__out),
    .select(mux_E__select)
  );

  //Wire declarations for instance 'mux_Econfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Econfig__CGRA_Clock;
  wire  mux_Econfig__CGRA_Enable;
  wire  mux_Econfig__CGRA_Reset;
  wire  mux_Econfig__ConfigIn;
  wire  mux_Econfig__ConfigOut;
  wire  mux_Econfig__Config_Clock;
  wire  mux_Econfig__Config_Reset;
  wire [1:0] mux_Econfig__Context;
  wire [0:0] mux_Econfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Econfig(
    .CGRA_Clock(mux_Econfig__CGRA_Clock),
    .CGRA_Enable(mux_Econfig__CGRA_Enable),
    .CGRA_Reset(mux_Econfig__CGRA_Reset),
    .ConfigIn(mux_Econfig__ConfigIn),
    .ConfigOut(mux_Econfig__ConfigOut),
    .Config_Clock(mux_Econfig__Config_Clock),
    .Config_Reset(mux_Econfig__Config_Reset),
    .Context(mux_Econfig__Context),
    .select(mux_Econfig__select)
  );

  //Wire declarations for instance 'mux_N' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_N__in0;
  wire [31:0] mux_N__in1;
  wire [31:0] mux_N__out;
  wire [0:0] mux_N__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_N(
    .in0(mux_N__in0),
    .in1(mux_N__in1),
    .out(mux_N__out),
    .select(mux_N__select)
  );

  //Wire declarations for instance 'mux_Nconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Nconfig__CGRA_Clock;
  wire  mux_Nconfig__CGRA_Enable;
  wire  mux_Nconfig__CGRA_Reset;
  wire  mux_Nconfig__ConfigIn;
  wire  mux_Nconfig__ConfigOut;
  wire  mux_Nconfig__Config_Clock;
  wire  mux_Nconfig__Config_Reset;
  wire [1:0] mux_Nconfig__Context;
  wire [0:0] mux_Nconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Nconfig(
    .CGRA_Clock(mux_Nconfig__CGRA_Clock),
    .CGRA_Enable(mux_Nconfig__CGRA_Enable),
    .CGRA_Reset(mux_Nconfig__CGRA_Reset),
    .ConfigIn(mux_Nconfig__ConfigIn),
    .ConfigOut(mux_Nconfig__ConfigOut),
    .Config_Clock(mux_Nconfig__Config_Clock),
    .Config_Reset(mux_Nconfig__Config_Reset),
    .Context(mux_Nconfig__Context),
    .select(mux_Nconfig__select)
  );

  //Wire declarations for instance 'mux_S' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_S__in0;
  wire [31:0] mux_S__in1;
  wire [31:0] mux_S__out;
  wire [0:0] mux_S__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_S(
    .in0(mux_S__in0),
    .in1(mux_S__in1),
    .out(mux_S__out),
    .select(mux_S__select)
  );

  //Wire declarations for instance 'mux_Sconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Sconfig__CGRA_Clock;
  wire  mux_Sconfig__CGRA_Enable;
  wire  mux_Sconfig__CGRA_Reset;
  wire  mux_Sconfig__ConfigIn;
  wire  mux_Sconfig__ConfigOut;
  wire  mux_Sconfig__Config_Clock;
  wire  mux_Sconfig__Config_Reset;
  wire [1:0] mux_Sconfig__Context;
  wire [0:0] mux_Sconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Sconfig(
    .CGRA_Clock(mux_Sconfig__CGRA_Clock),
    .CGRA_Enable(mux_Sconfig__CGRA_Enable),
    .CGRA_Reset(mux_Sconfig__CGRA_Reset),
    .ConfigIn(mux_Sconfig__ConfigIn),
    .ConfigOut(mux_Sconfig__ConfigOut),
    .Config_Clock(mux_Sconfig__Config_Clock),
    .Config_Reset(mux_Sconfig__Config_Reset),
    .Context(mux_Sconfig__Context),
    .select(mux_Sconfig__select)
  );

  //Wire declarations for instance 'mux_W' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_W__in0;
  wire [31:0] mux_W__in1;
  wire [31:0] mux_W__out;
  wire [0:0] mux_W__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_W(
    .in0(mux_W__in0),
    .in1(mux_W__in1),
    .out(mux_W__out),
    .select(mux_W__select)
  );

  //Wire declarations for instance 'mux_Wconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Wconfig__CGRA_Clock;
  wire  mux_Wconfig__CGRA_Enable;
  wire  mux_Wconfig__CGRA_Reset;
  wire  mux_Wconfig__ConfigIn;
  wire  mux_Wconfig__ConfigOut;
  wire  mux_Wconfig__Config_Clock;
  wire  mux_Wconfig__Config_Reset;
  wire [1:0] mux_Wconfig__Context;
  wire [0:0] mux_Wconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Wconfig(
    .CGRA_Clock(mux_Wconfig__CGRA_Clock),
    .CGRA_Enable(mux_Wconfig__CGRA_Enable),
    .CGRA_Reset(mux_Wconfig__CGRA_Reset),
    .ConfigIn(mux_Wconfig__ConfigIn),
    .ConfigOut(mux_Wconfig__ConfigOut),
    .Config_Clock(mux_Wconfig__Config_Clock),
    .Config_Reset(mux_Wconfig__Config_Reset),
    .Context(mux_Wconfig__Context),
    .select(mux_Wconfig__select)
  );

  //Wire declarations for instance 'regE' (Module cgrame_register_32b)
  wire  regE__CGRA_Clock;
  wire  regE__CGRA_Enable;
  wire  regE__CGRA_Reset;
  wire [0:0] regE__enable;
  wire [31:0] regE__in;
  wire [31:0] regE__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regE(
    .CGRA_Clock(regE__CGRA_Clock),
    .CGRA_Enable(regE__CGRA_Enable),
    .CGRA_Reset(regE__CGRA_Reset),
    .enable(regE__enable),
    .in(regE__in),
    .out(regE__out)
  );

  //Wire declarations for instance 'regEconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regEconfig__CGRA_Clock;
  wire  regEconfig__CGRA_Enable;
  wire  regEconfig__CGRA_Reset;
  wire  regEconfig__ConfigIn;
  wire  regEconfig__ConfigOut;
  wire  regEconfig__Config_Clock;
  wire  regEconfig__Config_Reset;
  wire [1:0] regEconfig__Context;
  wire [0:0] regEconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regEconfig(
    .CGRA_Clock(regEconfig__CGRA_Clock),
    .CGRA_Enable(regEconfig__CGRA_Enable),
    .CGRA_Reset(regEconfig__CGRA_Reset),
    .ConfigIn(regEconfig__ConfigIn),
    .ConfigOut(regEconfig__ConfigOut),
    .Config_Clock(regEconfig__Config_Clock),
    .Config_Reset(regEconfig__Config_Reset),
    .Context(regEconfig__Context),
    .select(regEconfig__select)
  );

  //Wire declarations for instance 'regN' (Module cgrame_register_32b)
  wire  regN__CGRA_Clock;
  wire  regN__CGRA_Enable;
  wire  regN__CGRA_Reset;
  wire [0:0] regN__enable;
  wire [31:0] regN__in;
  wire [31:0] regN__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regN(
    .CGRA_Clock(regN__CGRA_Clock),
    .CGRA_Enable(regN__CGRA_Enable),
    .CGRA_Reset(regN__CGRA_Reset),
    .enable(regN__enable),
    .in(regN__in),
    .out(regN__out)
  );

  //Wire declarations for instance 'regNconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regNconfig__CGRA_Clock;
  wire  regNconfig__CGRA_Enable;
  wire  regNconfig__CGRA_Reset;
  wire  regNconfig__ConfigIn;
  wire  regNconfig__ConfigOut;
  wire  regNconfig__Config_Clock;
  wire  regNconfig__Config_Reset;
  wire [1:0] regNconfig__Context;
  wire [0:0] regNconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regNconfig(
    .CGRA_Clock(regNconfig__CGRA_Clock),
    .CGRA_Enable(regNconfig__CGRA_Enable),
    .CGRA_Reset(regNconfig__CGRA_Reset),
    .ConfigIn(regNconfig__ConfigIn),
    .ConfigOut(regNconfig__ConfigOut),
    .Config_Clock(regNconfig__Config_Clock),
    .Config_Reset(regNconfig__Config_Reset),
    .Context(regNconfig__Context),
    .select(regNconfig__select)
  );

  //Wire declarations for instance 'regS' (Module cgrame_register_32b)
  wire  regS__CGRA_Clock;
  wire  regS__CGRA_Enable;
  wire  regS__CGRA_Reset;
  wire [0:0] regS__enable;
  wire [31:0] regS__in;
  wire [31:0] regS__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regS(
    .CGRA_Clock(regS__CGRA_Clock),
    .CGRA_Enable(regS__CGRA_Enable),
    .CGRA_Reset(regS__CGRA_Reset),
    .enable(regS__enable),
    .in(regS__in),
    .out(regS__out)
  );

  //Wire declarations for instance 'regSconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regSconfig__CGRA_Clock;
  wire  regSconfig__CGRA_Enable;
  wire  regSconfig__CGRA_Reset;
  wire  regSconfig__ConfigIn;
  wire  regSconfig__ConfigOut;
  wire  regSconfig__Config_Clock;
  wire  regSconfig__Config_Reset;
  wire [1:0] regSconfig__Context;
  wire [0:0] regSconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regSconfig(
    .CGRA_Clock(regSconfig__CGRA_Clock),
    .CGRA_Enable(regSconfig__CGRA_Enable),
    .CGRA_Reset(regSconfig__CGRA_Reset),
    .ConfigIn(regSconfig__ConfigIn),
    .ConfigOut(regSconfig__ConfigOut),
    .Config_Clock(regSconfig__Config_Clock),
    .Config_Reset(regSconfig__Config_Reset),
    .Context(regSconfig__Context),
    .select(regSconfig__select)
  );

  //Wire declarations for instance 'regW' (Module cgrame_register_32b)
  wire  regW__CGRA_Clock;
  wire  regW__CGRA_Enable;
  wire  regW__CGRA_Reset;
  wire [0:0] regW__enable;
  wire [31:0] regW__in;
  wire [31:0] regW__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regW(
    .CGRA_Clock(regW__CGRA_Clock),
    .CGRA_Enable(regW__CGRA_Enable),
    .CGRA_Reset(regW__CGRA_Reset),
    .enable(regW__enable),
    .in(regW__in),
    .out(regW__out)
  );

  //Wire declarations for instance 'regWconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regWconfig__CGRA_Clock;
  wire  regWconfig__CGRA_Enable;
  wire  regWconfig__CGRA_Reset;
  wire  regWconfig__ConfigIn;
  wire  regWconfig__ConfigOut;
  wire  regWconfig__Config_Clock;
  wire  regWconfig__Config_Reset;
  wire [1:0] regWconfig__Context;
  wire [0:0] regWconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regWconfig(
    .CGRA_Clock(regWconfig__CGRA_Clock),
    .CGRA_Enable(regWconfig__CGRA_Enable),
    .CGRA_Reset(regWconfig__CGRA_Reset),
    .ConfigIn(regWconfig__ConfigIn),
    .ConfigOut(regWconfig__ConfigOut),
    .Config_Clock(regWconfig__Config_Clock),
    .Config_Reset(regWconfig__Config_Reset),
    .Context(regWconfig__Context),
    .select(regWconfig__select)
  );

  //Wire declarations for instance 'rega' (Module cgrame_register_32b)
  wire  rega__CGRA_Clock;
  wire  rega__CGRA_Enable;
  wire  rega__CGRA_Reset;
  wire [0:0] rega__enable;
  wire [31:0] rega__in;
  wire [31:0] rega__out;
  cgrame_register_32b #(.contexts(3),.size(32)) rega(
    .CGRA_Clock(rega__CGRA_Clock),
    .CGRA_Enable(rega__CGRA_Enable),
    .CGRA_Reset(rega__CGRA_Reset),
    .enable(rega__enable),
    .in(rega__in),
    .out(rega__out)
  );

  //Wire declarations for instance 'regb' (Module cgrame_register_32b)
  wire  regb__CGRA_Clock;
  wire  regb__CGRA_Enable;
  wire  regb__CGRA_Reset;
  wire [0:0] regb__enable;
  wire [31:0] regb__in;
  wire [31:0] regb__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regb(
    .CGRA_Clock(regb__CGRA_Clock),
    .CGRA_Enable(regb__CGRA_Enable),
    .CGRA_Reset(regb__CGRA_Reset),
    .enable(regb__enable),
    .in(regb__in),
    .out(regb__out)
  );

  //All the connections
  assign ACT__CGRA_Clock = CGRA_Clock;
  assign ALU__CGRA_Clock = CGRA_Clock;
  assign RES__CGRA_Clock = CGRA_Clock;
  assign RESA__CGRA_Clock = CGRA_Clock;
  assign const_val__CGRA_Clock = CGRA_Clock;
  assign crossbar__CGRA_Clock = CGRA_Clock;
  assign regE__CGRA_Clock = CGRA_Clock;
  assign regN__CGRA_Clock = CGRA_Clock;
  assign regS__CGRA_Clock = CGRA_Clock;
  assign regW__CGRA_Clock = CGRA_Clock;
  assign rega__CGRA_Clock = CGRA_Clock;
  assign regb__CGRA_Clock = CGRA_Clock;
  assign ACTconfig__CGRA_Clock = CGRA_Clock;
  assign ALUconfig__CGRA_Clock = CGRA_Clock;
  assign RESAConfig__CGRA_Clock = CGRA_Clock;
  assign RESConfig__CGRA_Clock = CGRA_Clock;
  assign RegAConfig__CGRA_Clock = CGRA_Clock;
  assign RegBConfig__CGRA_Clock = CGRA_Clock;
  assign mux_Econfig__CGRA_Clock = CGRA_Clock;
  assign mux_Nconfig__CGRA_Clock = CGRA_Clock;
  assign mux_Sconfig__CGRA_Clock = CGRA_Clock;
  assign mux_Wconfig__CGRA_Clock = CGRA_Clock;
  assign regEconfig__CGRA_Clock = CGRA_Clock;
  assign regNconfig__CGRA_Clock = CGRA_Clock;
  assign regSconfig__CGRA_Clock = CGRA_Clock;
  assign regWconfig__CGRA_Clock = CGRA_Clock;
  assign ACT__CGRA_Reset = CGRA_Reset;
  assign ALU__CGRA_Reset = CGRA_Reset;
  assign RES__CGRA_Reset = CGRA_Reset;
  assign RESA__CGRA_Reset = CGRA_Reset;
  assign const_val__CGRA_Reset = CGRA_Reset;
  assign crossbar__CGRA_Reset = CGRA_Reset;
  assign regE__CGRA_Reset = CGRA_Reset;
  assign regN__CGRA_Reset = CGRA_Reset;
  assign regS__CGRA_Reset = CGRA_Reset;
  assign regW__CGRA_Reset = CGRA_Reset;
  assign rega__CGRA_Reset = CGRA_Reset;
  assign regb__CGRA_Reset = CGRA_Reset;
  assign ACTconfig__CGRA_Reset = CGRA_Reset;
  assign ALUconfig__CGRA_Reset = CGRA_Reset;
  assign RESAConfig__CGRA_Reset = CGRA_Reset;
  assign RESConfig__CGRA_Reset = CGRA_Reset;
  assign RegAConfig__CGRA_Reset = CGRA_Reset;
  assign RegBConfig__CGRA_Reset = CGRA_Reset;
  assign mux_Econfig__CGRA_Reset = CGRA_Reset;
  assign mux_Nconfig__CGRA_Reset = CGRA_Reset;
  assign mux_Sconfig__CGRA_Reset = CGRA_Reset;
  assign mux_Wconfig__CGRA_Reset = CGRA_Reset;
  assign regEconfig__CGRA_Reset = CGRA_Reset;
  assign regNconfig__CGRA_Reset = CGRA_Reset;
  assign regSconfig__CGRA_Reset = CGRA_Reset;
  assign regWconfig__CGRA_Reset = CGRA_Reset;
  assign ACT__CGRA_Enable = CGRA_Enable;
  assign ALU__CGRA_Enable = CGRA_Enable;
  assign RES__CGRA_Enable = CGRA_Enable;
  assign RESA__CGRA_Enable = CGRA_Enable;
  assign const_val__CGRA_Enable = CGRA_Enable;
  assign crossbar__CGRA_Enable = CGRA_Enable;
  assign regE__CGRA_Enable = CGRA_Enable;
  assign regN__CGRA_Enable = CGRA_Enable;
  assign regS__CGRA_Enable = CGRA_Enable;
  assign regW__CGRA_Enable = CGRA_Enable;
  assign rega__CGRA_Enable = CGRA_Enable;
  assign regb__CGRA_Enable = CGRA_Enable;
  assign ACTconfig__CGRA_Enable = CGRA_Enable;
  assign ALUconfig__CGRA_Enable = CGRA_Enable;
  assign RESAConfig__CGRA_Enable = CGRA_Enable;
  assign RESConfig__CGRA_Enable = CGRA_Enable;
  assign RegAConfig__CGRA_Enable = CGRA_Enable;
  assign RegBConfig__CGRA_Enable = CGRA_Enable;
  assign mux_Econfig__CGRA_Enable = CGRA_Enable;
  assign mux_Nconfig__CGRA_Enable = CGRA_Enable;
  assign mux_Sconfig__CGRA_Enable = CGRA_Enable;
  assign mux_Wconfig__CGRA_Enable = CGRA_Enable;
  assign regEconfig__CGRA_Enable = CGRA_Enable;
  assign regNconfig__CGRA_Enable = CGRA_Enable;
  assign regSconfig__CGRA_Enable = CGRA_Enable;
  assign regWconfig__CGRA_Enable = CGRA_Enable;
  assign const_val__Config_Clock = Config_Clock;
  assign crossbar__Config_Clock = Config_Clock;
  assign ACTconfig__Config_Clock = Config_Clock;
  assign ALUconfig__Config_Clock = Config_Clock;
  assign RESAConfig__Config_Clock = Config_Clock;
  assign RESConfig__Config_Clock = Config_Clock;
  assign RegAConfig__Config_Clock = Config_Clock;
  assign RegBConfig__Config_Clock = Config_Clock;
  assign mux_Econfig__Config_Clock = Config_Clock;
  assign mux_Nconfig__Config_Clock = Config_Clock;
  assign mux_Sconfig__Config_Clock = Config_Clock;
  assign mux_Wconfig__Config_Clock = Config_Clock;
  assign regEconfig__Config_Clock = Config_Clock;
  assign regNconfig__Config_Clock = Config_Clock;
  assign regSconfig__Config_Clock = Config_Clock;
  assign regWconfig__Config_Clock = Config_Clock;
  assign const_val__Config_Reset = Config_Reset;
  assign crossbar__Config_Reset = Config_Reset;
  assign ACTconfig__Config_Reset = Config_Reset;
  assign ALUconfig__Config_Reset = Config_Reset;
  assign RESAConfig__Config_Reset = Config_Reset;
  assign RESConfig__Config_Reset = Config_Reset;
  assign RegAConfig__Config_Reset = Config_Reset;
  assign RegBConfig__Config_Reset = Config_Reset;
  assign mux_Econfig__Config_Reset = Config_Reset;
  assign mux_Nconfig__Config_Reset = Config_Reset;
  assign mux_Sconfig__Config_Reset = Config_Reset;
  assign mux_Wconfig__Config_Reset = Config_Reset;
  assign regEconfig__Config_Reset = Config_Reset;
  assign regNconfig__Config_Reset = Config_Reset;
  assign regSconfig__Config_Reset = Config_Reset;
  assign regWconfig__Config_Reset = Config_Reset;
  assign crossbar__in4[31:0] = ALU__out[31:0];
  assign RES__in[31:0] = ALU__out[31:0];
  assign outN[31:0] = crossbar__out0[31:0];
  assign outE[31:0] = crossbar__out1[31:0];
  assign outS[31:0] = crossbar__out2[31:0];
  assign outW[31:0] = crossbar__out3[31:0];
  assign rega__in[31:0] = crossbar__out4[31:0];
  assign regb__in[31:0] = crossbar__out5[31:0];
  assign crossbar__in5[31:0] = RES__out[31:0];
  assign ALU__in_a[31:0] = rega__out[31:0];
  assign ACT__in_a[31:0] = rega__out[31:0];
  assign ALU__in_b[31:0] = regb__out[31:0];
  assign ACT__in_b[31:0] = regb__out[31:0];
  assign crossbar__in6[31:0] = const_val__out[31:0];
  assign mux_N__in1[31:0] = regN__out[31:0];
  assign crossbar__in0[31:0] = mux_N__out[31:0];
  assign regN__in[31:0] = inN[31:0];
  assign mux_N__in0[31:0] = inN[31:0];
  assign mux_E__in1[31:0] = regE__out[31:0];
  assign crossbar__in1[31:0] = mux_E__out[31:0];
  assign regE__in[31:0] = inE[31:0];
  assign mux_E__in0[31:0] = inE[31:0];
  assign mux_S__in1[31:0] = regS__out[31:0];
  assign crossbar__in2[31:0] = mux_S__out[31:0];
  assign regS__in[31:0] = inS[31:0];
  assign mux_S__in0[31:0] = inS[31:0];
  assign mux_W__in1[31:0] = regW__out[31:0];
  assign crossbar__in3[31:0] = mux_W__out[31:0];
  assign regW__in[31:0] = inW[31:0];
  assign mux_W__in0[31:0] = inW[31:0];
  assign RESA__in[31:0] = ACT__out[31:0];
  assign crossbar__in7[31:0] = ACT__out[31:0];
  assign crossbar__in8[31:0] = RESA__out[31:0];
  assign ALUconfig__Context[1:0] = Context[1:0];
  assign RegAConfig__Context[1:0] = Context[1:0];
  assign RegBConfig__Context[1:0] = Context[1:0];
  assign RESConfig__Context[1:0] = Context[1:0];
  assign regNconfig__Context[1:0] = Context[1:0];
  assign mux_Nconfig__Context[1:0] = Context[1:0];
  assign regEconfig__Context[1:0] = Context[1:0];
  assign mux_Econfig__Context[1:0] = Context[1:0];
  assign regSconfig__Context[1:0] = Context[1:0];
  assign mux_Sconfig__Context[1:0] = Context[1:0];
  assign regWconfig__Context[1:0] = Context[1:0];
  assign mux_Wconfig__Context[1:0] = Context[1:0];
  assign ACTconfig__Context[1:0] = Context[1:0];
  assign RESAConfig__Context[1:0] = Context[1:0];
  assign crossbar__Context[1:0] = Context[1:0];
  assign const_val__Context[1:0] = Context[1:0];
  assign ACT__select[0:0] = ACTconfig__select[0:0];
  assign ALU__select[3:0] = ALUconfig__select[3:0];
  assign RESA__enable[0:0] = RESAConfig__select[0:0];
  assign RES__enable[0:0] = RESConfig__select[0:0];
  assign rega__enable[0:0] = RegAConfig__select[0:0];
  assign regb__enable[0:0] = RegBConfig__select[0:0];
  assign mux_E__select[0:0] = mux_Econfig__select[0:0];
  assign mux_N__select[0:0] = mux_Nconfig__select[0:0];
  assign mux_S__select[0:0] = mux_Sconfig__select[0:0];
  assign mux_W__select[0:0] = mux_Wconfig__select[0:0];
  assign regE__enable[0:0] = regEconfig__select[0:0];
  assign regN__enable[0:0] = regNconfig__select[0:0];
  assign regS__enable[0:0] = regSconfig__select[0:0];
  assign regW__enable[0:0] = regWconfig__select[0:0];
  assign ACTconfig__ConfigIn = ConfigIn;
  assign ALUconfig__ConfigIn = ACTconfig__ConfigOut;
  assign RESAConfig__ConfigIn = ALUconfig__ConfigOut;
  assign RESConfig__ConfigIn = RESAConfig__ConfigOut;
  assign RegAConfig__ConfigIn = RESConfig__ConfigOut;
  assign RegBConfig__ConfigIn = RegAConfig__ConfigOut;
  assign mux_Econfig__ConfigIn = RegBConfig__ConfigOut;
  assign mux_Nconfig__ConfigIn = mux_Econfig__ConfigOut;
  assign mux_Sconfig__ConfigIn = mux_Nconfig__ConfigOut;
  assign mux_Wconfig__ConfigIn = mux_Sconfig__ConfigOut;
  assign regEconfig__ConfigIn = mux_Wconfig__ConfigOut;
  assign regNconfig__ConfigIn = regEconfig__ConfigOut;
  assign regSconfig__ConfigIn = regNconfig__ConfigOut;
  assign regWconfig__ConfigIn = regSconfig__ConfigOut;
  assign const_val__ConfigIn = regWconfig__ConfigOut;
  assign crossbar__ConfigIn = const_val__ConfigOut;
  assign ConfigOut = crossbar__ConfigOut;

endmodule //gru_peNESW_act_U7

module gru_peNESW_U6 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  input [31:0] inE,
  input [31:0] inN,
  input [31:0] inS,
  input [31:0] inW,
  output [31:0] outE,
  output [31:0] outN,
  output [31:0] outS,
  output [31:0] outW
);
  //Wire declarations for instance 'ALU' (Module func_32b_add_sub_multiply_and_or_xor_shl_ashr_lshr_cmp_U9)
  wire  ALU__CGRA_Clock;
  wire  ALU__CGRA_Enable;
  wire  ALU__CGRA_Reset;
  wire [31:0] ALU__in_a;
  wire [31:0] ALU__in_b;
  wire [31:0] ALU__out;
  wire [3:0] ALU__select;
  func_32b_add_sub_multiply_and_or_xor_shl_ashr_lshr_cmp_U9 ALU(
    .CGRA_Clock(ALU__CGRA_Clock),
    .CGRA_Enable(ALU__CGRA_Enable),
    .CGRA_Reset(ALU__CGRA_Reset),
    .in_a(ALU__in_a),
    .in_b(ALU__in_b),
    .out(ALU__out),
    .select(ALU__select)
  );

  //Wire declarations for instance 'ALUconfig' (Module cgrame_configcell_context_II_3_1_size4)
  wire  ALUconfig__CGRA_Clock;
  wire  ALUconfig__CGRA_Enable;
  wire  ALUconfig__CGRA_Reset;
  wire  ALUconfig__ConfigIn;
  wire  ALUconfig__ConfigOut;
  wire  ALUconfig__Config_Clock;
  wire  ALUconfig__Config_Reset;
  wire [1:0] ALUconfig__Context;
  wire [3:0] ALUconfig__select;
  cgrame_configcell_context_II_3_1_size4 #(.contexts(3),.size(4)) ALUconfig(
    .CGRA_Clock(ALUconfig__CGRA_Clock),
    .CGRA_Enable(ALUconfig__CGRA_Enable),
    .CGRA_Reset(ALUconfig__CGRA_Reset),
    .ConfigIn(ALUconfig__ConfigIn),
    .ConfigOut(ALUconfig__ConfigOut),
    .Config_Clock(ALUconfig__Config_Clock),
    .Config_Reset(ALUconfig__Config_Reset),
    .Context(ALUconfig__Context),
    .select(ALUconfig__select)
  );

  //Wire declarations for instance 'RES' (Module cgrame_register_32b)
  wire  RES__CGRA_Clock;
  wire  RES__CGRA_Enable;
  wire  RES__CGRA_Reset;
  wire [0:0] RES__enable;
  wire [31:0] RES__in;
  wire [31:0] RES__out;
  cgrame_register_32b #(.contexts(3),.size(32)) RES(
    .CGRA_Clock(RES__CGRA_Clock),
    .CGRA_Enable(RES__CGRA_Enable),
    .CGRA_Reset(RES__CGRA_Reset),
    .enable(RES__enable),
    .in(RES__in),
    .out(RES__out)
  );

  //Wire declarations for instance 'RESConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RESConfig__CGRA_Clock;
  wire  RESConfig__CGRA_Enable;
  wire  RESConfig__CGRA_Reset;
  wire  RESConfig__ConfigIn;
  wire  RESConfig__ConfigOut;
  wire  RESConfig__Config_Clock;
  wire  RESConfig__Config_Reset;
  wire [1:0] RESConfig__Context;
  wire [0:0] RESConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RESConfig(
    .CGRA_Clock(RESConfig__CGRA_Clock),
    .CGRA_Enable(RESConfig__CGRA_Enable),
    .CGRA_Reset(RESConfig__CGRA_Reset),
    .ConfigIn(RESConfig__ConfigIn),
    .ConfigOut(RESConfig__ConfigOut),
    .Config_Clock(RESConfig__Config_Clock),
    .Config_Reset(RESConfig__Config_Reset),
    .Context(RESConfig__Context),
    .select(RESConfig__select)
  );

  //Wire declarations for instance 'RegAConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegAConfig__CGRA_Clock;
  wire  RegAConfig__CGRA_Enable;
  wire  RegAConfig__CGRA_Reset;
  wire  RegAConfig__ConfigIn;
  wire  RegAConfig__ConfigOut;
  wire  RegAConfig__Config_Clock;
  wire  RegAConfig__Config_Reset;
  wire [1:0] RegAConfig__Context;
  wire [0:0] RegAConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegAConfig(
    .CGRA_Clock(RegAConfig__CGRA_Clock),
    .CGRA_Enable(RegAConfig__CGRA_Enable),
    .CGRA_Reset(RegAConfig__CGRA_Reset),
    .ConfigIn(RegAConfig__ConfigIn),
    .ConfigOut(RegAConfig__ConfigOut),
    .Config_Clock(RegAConfig__Config_Clock),
    .Config_Reset(RegAConfig__Config_Reset),
    .Context(RegAConfig__Context),
    .select(RegAConfig__select)
  );

  //Wire declarations for instance 'RegBConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegBConfig__CGRA_Clock;
  wire  RegBConfig__CGRA_Enable;
  wire  RegBConfig__CGRA_Reset;
  wire  RegBConfig__ConfigIn;
  wire  RegBConfig__ConfigOut;
  wire  RegBConfig__Config_Clock;
  wire  RegBConfig__Config_Reset;
  wire [1:0] RegBConfig__Context;
  wire [0:0] RegBConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegBConfig(
    .CGRA_Clock(RegBConfig__CGRA_Clock),
    .CGRA_Enable(RegBConfig__CGRA_Enable),
    .CGRA_Reset(RegBConfig__CGRA_Reset),
    .ConfigIn(RegBConfig__ConfigIn),
    .ConfigOut(RegBConfig__ConfigOut),
    .Config_Clock(RegBConfig__Config_Clock),
    .Config_Reset(RegBConfig__Config_Reset),
    .Context(RegBConfig__Context),
    .select(RegBConfig__select)
  );

  //Wire declarations for instance 'const_val' (Module const_32b_U11)
  wire  const_val__CGRA_Clock;
  wire  const_val__CGRA_Enable;
  wire  const_val__CGRA_Reset;
  wire  const_val__ConfigIn;
  wire  const_val__ConfigOut;
  wire  const_val__Config_Clock;
  wire  const_val__Config_Reset;
  wire [1:0] const_val__Context;
  wire [31:0] const_val__out;
  const_32b_U11 const_val(
    .CGRA_Clock(const_val__CGRA_Clock),
    .CGRA_Enable(const_val__CGRA_Enable),
    .CGRA_Reset(const_val__CGRA_Reset),
    .ConfigIn(const_val__ConfigIn),
    .ConfigOut(const_val__ConfigOut),
    .Config_Clock(const_val__Config_Clock),
    .Config_Reset(const_val__Config_Reset),
    .Context(const_val__Context),
    .out(const_val__out)
  );

  //Wire declarations for instance 'crossbar' (Module crossbar_7in_6out_32data_size_U12)
  wire  crossbar__CGRA_Clock;
  wire  crossbar__CGRA_Enable;
  wire  crossbar__CGRA_Reset;
  wire  crossbar__ConfigIn;
  wire  crossbar__ConfigOut;
  wire  crossbar__Config_Clock;
  wire  crossbar__Config_Reset;
  wire [1:0] crossbar__Context;
  wire [31:0] crossbar__in0;
  wire [31:0] crossbar__in1;
  wire [31:0] crossbar__in2;
  wire [31:0] crossbar__in3;
  wire [31:0] crossbar__in4;
  wire [31:0] crossbar__in5;
  wire [31:0] crossbar__in6;
  wire [31:0] crossbar__out0;
  wire [31:0] crossbar__out1;
  wire [31:0] crossbar__out2;
  wire [31:0] crossbar__out3;
  wire [31:0] crossbar__out4;
  wire [31:0] crossbar__out5;
  crossbar_7in_6out_32data_size_U12 crossbar(
    .CGRA_Clock(crossbar__CGRA_Clock),
    .CGRA_Enable(crossbar__CGRA_Enable),
    .CGRA_Reset(crossbar__CGRA_Reset),
    .ConfigIn(crossbar__ConfigIn),
    .ConfigOut(crossbar__ConfigOut),
    .Config_Clock(crossbar__Config_Clock),
    .Config_Reset(crossbar__Config_Reset),
    .Context(crossbar__Context),
    .in0(crossbar__in0),
    .in1(crossbar__in1),
    .in2(crossbar__in2),
    .in3(crossbar__in3),
    .in4(crossbar__in4),
    .in5(crossbar__in5),
    .in6(crossbar__in6),
    .out0(crossbar__out0),
    .out1(crossbar__out1),
    .out2(crossbar__out2),
    .out3(crossbar__out3),
    .out4(crossbar__out4),
    .out5(crossbar__out5)
  );

  //Wire declarations for instance 'mux_E' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_E__in0;
  wire [31:0] mux_E__in1;
  wire [31:0] mux_E__out;
  wire [0:0] mux_E__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_E(
    .in0(mux_E__in0),
    .in1(mux_E__in1),
    .out(mux_E__out),
    .select(mux_E__select)
  );

  //Wire declarations for instance 'mux_Econfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Econfig__CGRA_Clock;
  wire  mux_Econfig__CGRA_Enable;
  wire  mux_Econfig__CGRA_Reset;
  wire  mux_Econfig__ConfigIn;
  wire  mux_Econfig__ConfigOut;
  wire  mux_Econfig__Config_Clock;
  wire  mux_Econfig__Config_Reset;
  wire [1:0] mux_Econfig__Context;
  wire [0:0] mux_Econfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Econfig(
    .CGRA_Clock(mux_Econfig__CGRA_Clock),
    .CGRA_Enable(mux_Econfig__CGRA_Enable),
    .CGRA_Reset(mux_Econfig__CGRA_Reset),
    .ConfigIn(mux_Econfig__ConfigIn),
    .ConfigOut(mux_Econfig__ConfigOut),
    .Config_Clock(mux_Econfig__Config_Clock),
    .Config_Reset(mux_Econfig__Config_Reset),
    .Context(mux_Econfig__Context),
    .select(mux_Econfig__select)
  );

  //Wire declarations for instance 'mux_N' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_N__in0;
  wire [31:0] mux_N__in1;
  wire [31:0] mux_N__out;
  wire [0:0] mux_N__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_N(
    .in0(mux_N__in0),
    .in1(mux_N__in1),
    .out(mux_N__out),
    .select(mux_N__select)
  );

  //Wire declarations for instance 'mux_Nconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Nconfig__CGRA_Clock;
  wire  mux_Nconfig__CGRA_Enable;
  wire  mux_Nconfig__CGRA_Reset;
  wire  mux_Nconfig__ConfigIn;
  wire  mux_Nconfig__ConfigOut;
  wire  mux_Nconfig__Config_Clock;
  wire  mux_Nconfig__Config_Reset;
  wire [1:0] mux_Nconfig__Context;
  wire [0:0] mux_Nconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Nconfig(
    .CGRA_Clock(mux_Nconfig__CGRA_Clock),
    .CGRA_Enable(mux_Nconfig__CGRA_Enable),
    .CGRA_Reset(mux_Nconfig__CGRA_Reset),
    .ConfigIn(mux_Nconfig__ConfigIn),
    .ConfigOut(mux_Nconfig__ConfigOut),
    .Config_Clock(mux_Nconfig__Config_Clock),
    .Config_Reset(mux_Nconfig__Config_Reset),
    .Context(mux_Nconfig__Context),
    .select(mux_Nconfig__select)
  );

  //Wire declarations for instance 'mux_S' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_S__in0;
  wire [31:0] mux_S__in1;
  wire [31:0] mux_S__out;
  wire [0:0] mux_S__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_S(
    .in0(mux_S__in0),
    .in1(mux_S__in1),
    .out(mux_S__out),
    .select(mux_S__select)
  );

  //Wire declarations for instance 'mux_Sconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Sconfig__CGRA_Clock;
  wire  mux_Sconfig__CGRA_Enable;
  wire  mux_Sconfig__CGRA_Reset;
  wire  mux_Sconfig__ConfigIn;
  wire  mux_Sconfig__ConfigOut;
  wire  mux_Sconfig__Config_Clock;
  wire  mux_Sconfig__Config_Reset;
  wire [1:0] mux_Sconfig__Context;
  wire [0:0] mux_Sconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Sconfig(
    .CGRA_Clock(mux_Sconfig__CGRA_Clock),
    .CGRA_Enable(mux_Sconfig__CGRA_Enable),
    .CGRA_Reset(mux_Sconfig__CGRA_Reset),
    .ConfigIn(mux_Sconfig__ConfigIn),
    .ConfigOut(mux_Sconfig__ConfigOut),
    .Config_Clock(mux_Sconfig__Config_Clock),
    .Config_Reset(mux_Sconfig__Config_Reset),
    .Context(mux_Sconfig__Context),
    .select(mux_Sconfig__select)
  );

  //Wire declarations for instance 'mux_W' (Module cgrame_mux_2to1_32b)
  wire [31:0] mux_W__in0;
  wire [31:0] mux_W__in1;
  wire [31:0] mux_W__out;
  wire [0:0] mux_W__select;
  cgrame_mux_2to1_32b #(.contexts(3),.size(32)) mux_W(
    .in0(mux_W__in0),
    .in1(mux_W__in1),
    .out(mux_W__out),
    .select(mux_W__select)
  );

  //Wire declarations for instance 'mux_Wconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  mux_Wconfig__CGRA_Clock;
  wire  mux_Wconfig__CGRA_Enable;
  wire  mux_Wconfig__CGRA_Reset;
  wire  mux_Wconfig__ConfigIn;
  wire  mux_Wconfig__ConfigOut;
  wire  mux_Wconfig__Config_Clock;
  wire  mux_Wconfig__Config_Reset;
  wire [1:0] mux_Wconfig__Context;
  wire [0:0] mux_Wconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) mux_Wconfig(
    .CGRA_Clock(mux_Wconfig__CGRA_Clock),
    .CGRA_Enable(mux_Wconfig__CGRA_Enable),
    .CGRA_Reset(mux_Wconfig__CGRA_Reset),
    .ConfigIn(mux_Wconfig__ConfigIn),
    .ConfigOut(mux_Wconfig__ConfigOut),
    .Config_Clock(mux_Wconfig__Config_Clock),
    .Config_Reset(mux_Wconfig__Config_Reset),
    .Context(mux_Wconfig__Context),
    .select(mux_Wconfig__select)
  );

  //Wire declarations for instance 'regE' (Module cgrame_register_32b)
  wire  regE__CGRA_Clock;
  wire  regE__CGRA_Enable;
  wire  regE__CGRA_Reset;
  wire [0:0] regE__enable;
  wire [31:0] regE__in;
  wire [31:0] regE__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regE(
    .CGRA_Clock(regE__CGRA_Clock),
    .CGRA_Enable(regE__CGRA_Enable),
    .CGRA_Reset(regE__CGRA_Reset),
    .enable(regE__enable),
    .in(regE__in),
    .out(regE__out)
  );

  //Wire declarations for instance 'regEconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regEconfig__CGRA_Clock;
  wire  regEconfig__CGRA_Enable;
  wire  regEconfig__CGRA_Reset;
  wire  regEconfig__ConfigIn;
  wire  regEconfig__ConfigOut;
  wire  regEconfig__Config_Clock;
  wire  regEconfig__Config_Reset;
  wire [1:0] regEconfig__Context;
  wire [0:0] regEconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regEconfig(
    .CGRA_Clock(regEconfig__CGRA_Clock),
    .CGRA_Enable(regEconfig__CGRA_Enable),
    .CGRA_Reset(regEconfig__CGRA_Reset),
    .ConfigIn(regEconfig__ConfigIn),
    .ConfigOut(regEconfig__ConfigOut),
    .Config_Clock(regEconfig__Config_Clock),
    .Config_Reset(regEconfig__Config_Reset),
    .Context(regEconfig__Context),
    .select(regEconfig__select)
  );

  //Wire declarations for instance 'regN' (Module cgrame_register_32b)
  wire  regN__CGRA_Clock;
  wire  regN__CGRA_Enable;
  wire  regN__CGRA_Reset;
  wire [0:0] regN__enable;
  wire [31:0] regN__in;
  wire [31:0] regN__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regN(
    .CGRA_Clock(regN__CGRA_Clock),
    .CGRA_Enable(regN__CGRA_Enable),
    .CGRA_Reset(regN__CGRA_Reset),
    .enable(regN__enable),
    .in(regN__in),
    .out(regN__out)
  );

  //Wire declarations for instance 'regNconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regNconfig__CGRA_Clock;
  wire  regNconfig__CGRA_Enable;
  wire  regNconfig__CGRA_Reset;
  wire  regNconfig__ConfigIn;
  wire  regNconfig__ConfigOut;
  wire  regNconfig__Config_Clock;
  wire  regNconfig__Config_Reset;
  wire [1:0] regNconfig__Context;
  wire [0:0] regNconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regNconfig(
    .CGRA_Clock(regNconfig__CGRA_Clock),
    .CGRA_Enable(regNconfig__CGRA_Enable),
    .CGRA_Reset(regNconfig__CGRA_Reset),
    .ConfigIn(regNconfig__ConfigIn),
    .ConfigOut(regNconfig__ConfigOut),
    .Config_Clock(regNconfig__Config_Clock),
    .Config_Reset(regNconfig__Config_Reset),
    .Context(regNconfig__Context),
    .select(regNconfig__select)
  );

  //Wire declarations for instance 'regS' (Module cgrame_register_32b)
  wire  regS__CGRA_Clock;
  wire  regS__CGRA_Enable;
  wire  regS__CGRA_Reset;
  wire [0:0] regS__enable;
  wire [31:0] regS__in;
  wire [31:0] regS__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regS(
    .CGRA_Clock(regS__CGRA_Clock),
    .CGRA_Enable(regS__CGRA_Enable),
    .CGRA_Reset(regS__CGRA_Reset),
    .enable(regS__enable),
    .in(regS__in),
    .out(regS__out)
  );

  //Wire declarations for instance 'regSconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regSconfig__CGRA_Clock;
  wire  regSconfig__CGRA_Enable;
  wire  regSconfig__CGRA_Reset;
  wire  regSconfig__ConfigIn;
  wire  regSconfig__ConfigOut;
  wire  regSconfig__Config_Clock;
  wire  regSconfig__Config_Reset;
  wire [1:0] regSconfig__Context;
  wire [0:0] regSconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regSconfig(
    .CGRA_Clock(regSconfig__CGRA_Clock),
    .CGRA_Enable(regSconfig__CGRA_Enable),
    .CGRA_Reset(regSconfig__CGRA_Reset),
    .ConfigIn(regSconfig__ConfigIn),
    .ConfigOut(regSconfig__ConfigOut),
    .Config_Clock(regSconfig__Config_Clock),
    .Config_Reset(regSconfig__Config_Reset),
    .Context(regSconfig__Context),
    .select(regSconfig__select)
  );

  //Wire declarations for instance 'regW' (Module cgrame_register_32b)
  wire  regW__CGRA_Clock;
  wire  regW__CGRA_Enable;
  wire  regW__CGRA_Reset;
  wire [0:0] regW__enable;
  wire [31:0] regW__in;
  wire [31:0] regW__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regW(
    .CGRA_Clock(regW__CGRA_Clock),
    .CGRA_Enable(regW__CGRA_Enable),
    .CGRA_Reset(regW__CGRA_Reset),
    .enable(regW__enable),
    .in(regW__in),
    .out(regW__out)
  );

  //Wire declarations for instance 'regWconfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  regWconfig__CGRA_Clock;
  wire  regWconfig__CGRA_Enable;
  wire  regWconfig__CGRA_Reset;
  wire  regWconfig__ConfigIn;
  wire  regWconfig__ConfigOut;
  wire  regWconfig__Config_Clock;
  wire  regWconfig__Config_Reset;
  wire [1:0] regWconfig__Context;
  wire [0:0] regWconfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) regWconfig(
    .CGRA_Clock(regWconfig__CGRA_Clock),
    .CGRA_Enable(regWconfig__CGRA_Enable),
    .CGRA_Reset(regWconfig__CGRA_Reset),
    .ConfigIn(regWconfig__ConfigIn),
    .ConfigOut(regWconfig__ConfigOut),
    .Config_Clock(regWconfig__Config_Clock),
    .Config_Reset(regWconfig__Config_Reset),
    .Context(regWconfig__Context),
    .select(regWconfig__select)
  );

  //Wire declarations for instance 'rega' (Module cgrame_register_32b)
  wire  rega__CGRA_Clock;
  wire  rega__CGRA_Enable;
  wire  rega__CGRA_Reset;
  wire [0:0] rega__enable;
  wire [31:0] rega__in;
  wire [31:0] rega__out;
  cgrame_register_32b #(.contexts(3),.size(32)) rega(
    .CGRA_Clock(rega__CGRA_Clock),
    .CGRA_Enable(rega__CGRA_Enable),
    .CGRA_Reset(rega__CGRA_Reset),
    .enable(rega__enable),
    .in(rega__in),
    .out(rega__out)
  );

  //Wire declarations for instance 'regb' (Module cgrame_register_32b)
  wire  regb__CGRA_Clock;
  wire  regb__CGRA_Enable;
  wire  regb__CGRA_Reset;
  wire [0:0] regb__enable;
  wire [31:0] regb__in;
  wire [31:0] regb__out;
  cgrame_register_32b #(.contexts(3),.size(32)) regb(
    .CGRA_Clock(regb__CGRA_Clock),
    .CGRA_Enable(regb__CGRA_Enable),
    .CGRA_Reset(regb__CGRA_Reset),
    .enable(regb__enable),
    .in(regb__in),
    .out(regb__out)
  );

  //All the connections
  assign ALU__CGRA_Clock = CGRA_Clock;
  assign RES__CGRA_Clock = CGRA_Clock;
  assign const_val__CGRA_Clock = CGRA_Clock;
  assign crossbar__CGRA_Clock = CGRA_Clock;
  assign regE__CGRA_Clock = CGRA_Clock;
  assign regN__CGRA_Clock = CGRA_Clock;
  assign regS__CGRA_Clock = CGRA_Clock;
  assign regW__CGRA_Clock = CGRA_Clock;
  assign rega__CGRA_Clock = CGRA_Clock;
  assign regb__CGRA_Clock = CGRA_Clock;
  assign ALUconfig__CGRA_Clock = CGRA_Clock;
  assign RESConfig__CGRA_Clock = CGRA_Clock;
  assign RegAConfig__CGRA_Clock = CGRA_Clock;
  assign RegBConfig__CGRA_Clock = CGRA_Clock;
  assign mux_Econfig__CGRA_Clock = CGRA_Clock;
  assign mux_Nconfig__CGRA_Clock = CGRA_Clock;
  assign mux_Sconfig__CGRA_Clock = CGRA_Clock;
  assign mux_Wconfig__CGRA_Clock = CGRA_Clock;
  assign regEconfig__CGRA_Clock = CGRA_Clock;
  assign regNconfig__CGRA_Clock = CGRA_Clock;
  assign regSconfig__CGRA_Clock = CGRA_Clock;
  assign regWconfig__CGRA_Clock = CGRA_Clock;
  assign ALU__CGRA_Reset = CGRA_Reset;
  assign RES__CGRA_Reset = CGRA_Reset;
  assign const_val__CGRA_Reset = CGRA_Reset;
  assign crossbar__CGRA_Reset = CGRA_Reset;
  assign regE__CGRA_Reset = CGRA_Reset;
  assign regN__CGRA_Reset = CGRA_Reset;
  assign regS__CGRA_Reset = CGRA_Reset;
  assign regW__CGRA_Reset = CGRA_Reset;
  assign rega__CGRA_Reset = CGRA_Reset;
  assign regb__CGRA_Reset = CGRA_Reset;
  assign ALUconfig__CGRA_Reset = CGRA_Reset;
  assign RESConfig__CGRA_Reset = CGRA_Reset;
  assign RegAConfig__CGRA_Reset = CGRA_Reset;
  assign RegBConfig__CGRA_Reset = CGRA_Reset;
  assign mux_Econfig__CGRA_Reset = CGRA_Reset;
  assign mux_Nconfig__CGRA_Reset = CGRA_Reset;
  assign mux_Sconfig__CGRA_Reset = CGRA_Reset;
  assign mux_Wconfig__CGRA_Reset = CGRA_Reset;
  assign regEconfig__CGRA_Reset = CGRA_Reset;
  assign regNconfig__CGRA_Reset = CGRA_Reset;
  assign regSconfig__CGRA_Reset = CGRA_Reset;
  assign regWconfig__CGRA_Reset = CGRA_Reset;
  assign ALU__CGRA_Enable = CGRA_Enable;
  assign RES__CGRA_Enable = CGRA_Enable;
  assign const_val__CGRA_Enable = CGRA_Enable;
  assign crossbar__CGRA_Enable = CGRA_Enable;
  assign regE__CGRA_Enable = CGRA_Enable;
  assign regN__CGRA_Enable = CGRA_Enable;
  assign regS__CGRA_Enable = CGRA_Enable;
  assign regW__CGRA_Enable = CGRA_Enable;
  assign rega__CGRA_Enable = CGRA_Enable;
  assign regb__CGRA_Enable = CGRA_Enable;
  assign ALUconfig__CGRA_Enable = CGRA_Enable;
  assign RESConfig__CGRA_Enable = CGRA_Enable;
  assign RegAConfig__CGRA_Enable = CGRA_Enable;
  assign RegBConfig__CGRA_Enable = CGRA_Enable;
  assign mux_Econfig__CGRA_Enable = CGRA_Enable;
  assign mux_Nconfig__CGRA_Enable = CGRA_Enable;
  assign mux_Sconfig__CGRA_Enable = CGRA_Enable;
  assign mux_Wconfig__CGRA_Enable = CGRA_Enable;
  assign regEconfig__CGRA_Enable = CGRA_Enable;
  assign regNconfig__CGRA_Enable = CGRA_Enable;
  assign regSconfig__CGRA_Enable = CGRA_Enable;
  assign regWconfig__CGRA_Enable = CGRA_Enable;
  assign const_val__Config_Clock = Config_Clock;
  assign crossbar__Config_Clock = Config_Clock;
  assign ALUconfig__Config_Clock = Config_Clock;
  assign RESConfig__Config_Clock = Config_Clock;
  assign RegAConfig__Config_Clock = Config_Clock;
  assign RegBConfig__Config_Clock = Config_Clock;
  assign mux_Econfig__Config_Clock = Config_Clock;
  assign mux_Nconfig__Config_Clock = Config_Clock;
  assign mux_Sconfig__Config_Clock = Config_Clock;
  assign mux_Wconfig__Config_Clock = Config_Clock;
  assign regEconfig__Config_Clock = Config_Clock;
  assign regNconfig__Config_Clock = Config_Clock;
  assign regSconfig__Config_Clock = Config_Clock;
  assign regWconfig__Config_Clock = Config_Clock;
  assign const_val__Config_Reset = Config_Reset;
  assign crossbar__Config_Reset = Config_Reset;
  assign ALUconfig__Config_Reset = Config_Reset;
  assign RESConfig__Config_Reset = Config_Reset;
  assign RegAConfig__Config_Reset = Config_Reset;
  assign RegBConfig__Config_Reset = Config_Reset;
  assign mux_Econfig__Config_Reset = Config_Reset;
  assign mux_Nconfig__Config_Reset = Config_Reset;
  assign mux_Sconfig__Config_Reset = Config_Reset;
  assign mux_Wconfig__Config_Reset = Config_Reset;
  assign regEconfig__Config_Reset = Config_Reset;
  assign regNconfig__Config_Reset = Config_Reset;
  assign regSconfig__Config_Reset = Config_Reset;
  assign regWconfig__Config_Reset = Config_Reset;
  assign crossbar__in4[31:0] = ALU__out[31:0];
  assign RES__in[31:0] = ALU__out[31:0];
  assign outN[31:0] = crossbar__out0[31:0];
  assign outE[31:0] = crossbar__out1[31:0];
  assign outS[31:0] = crossbar__out2[31:0];
  assign outW[31:0] = crossbar__out3[31:0];
  assign rega__in[31:0] = crossbar__out4[31:0];
  assign regb__in[31:0] = crossbar__out5[31:0];
  assign crossbar__in5[31:0] = RES__out[31:0];
  assign ALU__in_a[31:0] = rega__out[31:0];
  assign ALU__in_b[31:0] = regb__out[31:0];
  assign crossbar__in6[31:0] = const_val__out[31:0];
  assign mux_N__in1[31:0] = regN__out[31:0];
  assign crossbar__in0[31:0] = mux_N__out[31:0];
  assign regN__in[31:0] = inN[31:0];
  assign mux_N__in0[31:0] = inN[31:0];
  assign mux_E__in1[31:0] = regE__out[31:0];
  assign crossbar__in1[31:0] = mux_E__out[31:0];
  assign regE__in[31:0] = inE[31:0];
  assign mux_E__in0[31:0] = inE[31:0];
  assign mux_S__in1[31:0] = regS__out[31:0];
  assign crossbar__in2[31:0] = mux_S__out[31:0];
  assign regS__in[31:0] = inS[31:0];
  assign mux_S__in0[31:0] = inS[31:0];
  assign mux_W__in1[31:0] = regW__out[31:0];
  assign crossbar__in3[31:0] = mux_W__out[31:0];
  assign regW__in[31:0] = inW[31:0];
  assign mux_W__in0[31:0] = inW[31:0];
  assign ALUconfig__Context[1:0] = Context[1:0];
  assign RegAConfig__Context[1:0] = Context[1:0];
  assign RegBConfig__Context[1:0] = Context[1:0];
  assign RESConfig__Context[1:0] = Context[1:0];
  assign regNconfig__Context[1:0] = Context[1:0];
  assign mux_Nconfig__Context[1:0] = Context[1:0];
  assign regEconfig__Context[1:0] = Context[1:0];
  assign mux_Econfig__Context[1:0] = Context[1:0];
  assign regSconfig__Context[1:0] = Context[1:0];
  assign mux_Sconfig__Context[1:0] = Context[1:0];
  assign regWconfig__Context[1:0] = Context[1:0];
  assign mux_Wconfig__Context[1:0] = Context[1:0];
  assign crossbar__Context[1:0] = Context[1:0];
  assign const_val__Context[1:0] = Context[1:0];
  assign ALU__select[3:0] = ALUconfig__select[3:0];
  assign RES__enable[0:0] = RESConfig__select[0:0];
  assign rega__enable[0:0] = RegAConfig__select[0:0];
  assign regb__enable[0:0] = RegBConfig__select[0:0];
  assign mux_E__select[0:0] = mux_Econfig__select[0:0];
  assign mux_N__select[0:0] = mux_Nconfig__select[0:0];
  assign mux_S__select[0:0] = mux_Sconfig__select[0:0];
  assign mux_W__select[0:0] = mux_Wconfig__select[0:0];
  assign regE__enable[0:0] = regEconfig__select[0:0];
  assign regN__enable[0:0] = regNconfig__select[0:0];
  assign regS__enable[0:0] = regSconfig__select[0:0];
  assign regW__enable[0:0] = regWconfig__select[0:0];
  assign ALUconfig__ConfigIn = ConfigIn;
  assign RESConfig__ConfigIn = ALUconfig__ConfigOut;
  assign RegAConfig__ConfigIn = RESConfig__ConfigOut;
  assign RegBConfig__ConfigIn = RegAConfig__ConfigOut;
  assign mux_Econfig__ConfigIn = RegBConfig__ConfigOut;
  assign mux_Nconfig__ConfigIn = mux_Econfig__ConfigOut;
  assign mux_Sconfig__ConfigIn = mux_Nconfig__ConfigOut;
  assign mux_Wconfig__ConfigIn = mux_Sconfig__ConfigOut;
  assign regEconfig__ConfigIn = mux_Wconfig__ConfigOut;
  assign regNconfig__ConfigIn = regEconfig__ConfigOut;
  assign regSconfig__ConfigIn = regNconfig__ConfigOut;
  assign regWconfig__ConfigIn = regSconfig__ConfigOut;
  assign const_val__ConfigIn = regWconfig__ConfigOut;
  assign crossbar__ConfigIn = const_val__ConfigOut;
  assign ConfigOut = crossbar__ConfigOut;

endmodule //gru_peNESW_U6

module cgrame_tristate_32b #(parameter contexts=1, parameter size=1) (
  enable,
  in,
  out,
  bidir_in,
  bidir_out
);
    input [0:0] enable;
    input [size-1:0] in;
    output [size-1:0] out;
    input [size-1:0] bidir_in;
    output [size-1:0] bidir_out;
    assign out = enable ? in : bidir_in;
    assign bidir_out = out;

endmodule //cgrame_tristate_32b

module io_32b_U3 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [1:0] Context,
  input [31:0] IOPin_bidir_in,
  output [31:0] IOPin_bidir_out,
  input [31:0] in,
  output [31:0] out
);
  //Wire declarations for instance 'IOPin' (Module cgrame_tristate_32b)
  wire [31:0] IOPin__bidir_in;
  wire [31:0] IOPin__bidir_out;
  wire [0:0] IOPin__enable;
  wire [31:0] IOPin__in;
  wire [31:0] IOPin__out;
  cgrame_tristate_32b #(.contexts(3),.size(32)) IOPin(
    .bidir_in(IOPin__bidir_in),
    .bidir_out(IOPin__bidir_out),
    .enable(IOPin__enable),
    .in(IOPin__in),
    .out(IOPin__out)
  );

  //Wire declarations for instance 'IOPinConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  IOPinConfig__CGRA_Clock;
  wire  IOPinConfig__CGRA_Enable;
  wire  IOPinConfig__CGRA_Reset;
  wire  IOPinConfig__ConfigIn;
  wire  IOPinConfig__ConfigOut;
  wire  IOPinConfig__Config_Clock;
  wire  IOPinConfig__Config_Reset;
  wire [1:0] IOPinConfig__Context;
  wire [0:0] IOPinConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) IOPinConfig(
    .CGRA_Clock(IOPinConfig__CGRA_Clock),
    .CGRA_Enable(IOPinConfig__CGRA_Enable),
    .CGRA_Reset(IOPinConfig__CGRA_Reset),
    .ConfigIn(IOPinConfig__ConfigIn),
    .ConfigOut(IOPinConfig__ConfigOut),
    .Config_Clock(IOPinConfig__Config_Clock),
    .Config_Reset(IOPinConfig__Config_Reset),
    .Context(IOPinConfig__Context),
    .select(IOPinConfig__select)
  );

  //Wire declarations for instance 'RegInConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegInConfig__CGRA_Clock;
  wire  RegInConfig__CGRA_Enable;
  wire  RegInConfig__CGRA_Reset;
  wire  RegInConfig__ConfigIn;
  wire  RegInConfig__ConfigOut;
  wire  RegInConfig__Config_Clock;
  wire  RegInConfig__Config_Reset;
  wire [1:0] RegInConfig__Context;
  wire [0:0] RegInConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegInConfig(
    .CGRA_Clock(RegInConfig__CGRA_Clock),
    .CGRA_Enable(RegInConfig__CGRA_Enable),
    .CGRA_Reset(RegInConfig__CGRA_Reset),
    .ConfigIn(RegInConfig__ConfigIn),
    .ConfigOut(RegInConfig__ConfigOut),
    .Config_Clock(RegInConfig__Config_Clock),
    .Config_Reset(RegInConfig__Config_Reset),
    .Context(RegInConfig__Context),
    .select(RegInConfig__select)
  );

  //Wire declarations for instance 'RegOutConfig' (Module cgrame_configcell_context_II_3_1_size1)
  wire  RegOutConfig__CGRA_Clock;
  wire  RegOutConfig__CGRA_Enable;
  wire  RegOutConfig__CGRA_Reset;
  wire  RegOutConfig__ConfigIn;
  wire  RegOutConfig__ConfigOut;
  wire  RegOutConfig__Config_Clock;
  wire  RegOutConfig__Config_Reset;
  wire [1:0] RegOutConfig__Context;
  wire [0:0] RegOutConfig__select;
  cgrame_configcell_context_II_3_1_size1 #(.contexts(3),.size(1)) RegOutConfig(
    .CGRA_Clock(RegOutConfig__CGRA_Clock),
    .CGRA_Enable(RegOutConfig__CGRA_Enable),
    .CGRA_Reset(RegOutConfig__CGRA_Reset),
    .ConfigIn(RegOutConfig__ConfigIn),
    .ConfigOut(RegOutConfig__ConfigOut),
    .Config_Clock(RegOutConfig__Config_Clock),
    .Config_Reset(RegOutConfig__Config_Reset),
    .Context(RegOutConfig__Context),
    .select(RegOutConfig__select)
  );

  //Wire declarations for instance 'reg_in' (Module cgrame_register_32b)
  wire  reg_in__CGRA_Clock;
  wire  reg_in__CGRA_Enable;
  wire  reg_in__CGRA_Reset;
  wire [0:0] reg_in__enable;
  wire [31:0] reg_in__in;
  wire [31:0] reg_in__out;
  cgrame_register_32b #(.contexts(3),.size(32)) reg_in(
    .CGRA_Clock(reg_in__CGRA_Clock),
    .CGRA_Enable(reg_in__CGRA_Enable),
    .CGRA_Reset(reg_in__CGRA_Reset),
    .enable(reg_in__enable),
    .in(reg_in__in),
    .out(reg_in__out)
  );

  //Wire declarations for instance 'reg_out' (Module cgrame_register_32b)
  wire  reg_out__CGRA_Clock;
  wire  reg_out__CGRA_Enable;
  wire  reg_out__CGRA_Reset;
  wire [0:0] reg_out__enable;
  wire [31:0] reg_out__in;
  wire [31:0] reg_out__out;
  cgrame_register_32b #(.contexts(3),.size(32)) reg_out(
    .CGRA_Clock(reg_out__CGRA_Clock),
    .CGRA_Enable(reg_out__CGRA_Enable),
    .CGRA_Reset(reg_out__CGRA_Reset),
    .enable(reg_out__enable),
    .in(reg_out__in),
    .out(reg_out__out)
  );

  //All the connections
  assign reg_in__CGRA_Clock = CGRA_Clock;
  assign reg_out__CGRA_Clock = CGRA_Clock;
  assign IOPinConfig__CGRA_Clock = CGRA_Clock;
  assign RegInConfig__CGRA_Clock = CGRA_Clock;
  assign RegOutConfig__CGRA_Clock = CGRA_Clock;
  assign reg_in__CGRA_Reset = CGRA_Reset;
  assign reg_out__CGRA_Reset = CGRA_Reset;
  assign IOPinConfig__CGRA_Reset = CGRA_Reset;
  assign RegInConfig__CGRA_Reset = CGRA_Reset;
  assign RegOutConfig__CGRA_Reset = CGRA_Reset;
  assign reg_in__CGRA_Enable = CGRA_Enable;
  assign reg_out__CGRA_Enable = CGRA_Enable;
  assign IOPinConfig__CGRA_Enable = CGRA_Enable;
  assign RegInConfig__CGRA_Enable = CGRA_Enable;
  assign RegOutConfig__CGRA_Enable = CGRA_Enable;
  assign IOPinConfig__Config_Clock = Config_Clock;
  assign RegInConfig__Config_Clock = Config_Clock;
  assign RegOutConfig__Config_Clock = Config_Clock;
  assign IOPinConfig__Config_Reset = Config_Reset;
  assign RegInConfig__Config_Reset = Config_Reset;
  assign RegOutConfig__Config_Reset = Config_Reset;
  assign reg_in__in[31:0] = in[31:0];
  assign IOPinConfig__Context[1:0] = Context[1:0];
  assign RegInConfig__Context[1:0] = Context[1:0];
  assign RegOutConfig__Context[1:0] = Context[1:0];
  assign IOPin__in[31:0] = reg_in__out[31:0];
  assign out[31:0] = reg_out__out[31:0];
  assign reg_out__in[31:0] = IOPin__out[31:0];
  assign IOPin__enable[0:0] = IOPinConfig__select[0:0];
  assign reg_in__enable[0:0] = RegInConfig__select[0:0];
  assign reg_out__enable[0:0] = RegOutConfig__select[0:0];
  assign IOPinConfig__ConfigIn = ConfigIn;
  assign RegInConfig__ConfigIn = IOPinConfig__ConfigOut;
  assign RegOutConfig__ConfigIn = RegInConfig__ConfigOut;
  assign ConfigOut = RegOutConfig__ConfigOut;
  assign IOPin__bidir_in[31:0] = IOPin_bidir_in[31:0];
  assign IOPin_bidir_out[31:0] = IOPin__bidir_out[31:0];

endmodule //io_32b_U3

module cgra_U0 (
  input  CGRA_Clock,
  input  CGRA_Enable,
  input  CGRA_Reset,
  input  ConfigIn,
  output  ConfigOut,
  input  Config_Clock,
  input  Config_Reset,
  input [31:0] io_bottom_0_IOPin_bidir_in,
  output [31:0] io_bottom_0_IOPin_bidir_out,
  input [31:0] io_bottom_1_IOPin_bidir_in,
  output [31:0] io_bottom_1_IOPin_bidir_out,
  input [31:0] io_bottom_2_IOPin_bidir_in,
  output [31:0] io_bottom_2_IOPin_bidir_out,
  input [31:0] io_bottom_3_IOPin_bidir_in,
  output [31:0] io_bottom_3_IOPin_bidir_out,
  input [31:0] io_top_0_IOPin_bidir_in,
  output [31:0] io_top_0_IOPin_bidir_out,
  input [31:0] io_top_1_IOPin_bidir_in,
  output [31:0] io_top_1_IOPin_bidir_out,
  input [31:0] io_top_2_IOPin_bidir_in,
  output [31:0] io_top_2_IOPin_bidir_out,
  input [31:0] io_top_3_IOPin_bidir_in,
  output [31:0] io_top_3_IOPin_bidir_out,
  output [31:0] mem_0_mem_unit_addr_to_ram,
  output [31:0] mem_0_mem_unit_data_in_to_ram,
  input [31:0] mem_0_mem_unit_data_out_from_ram,
  output [0:0] mem_0_mem_unit_w_rq_to_ram,
  output [31:0] mem_1_mem_unit_addr_to_ram,
  output [31:0] mem_1_mem_unit_data_in_to_ram,
  input [31:0] mem_1_mem_unit_data_out_from_ram,
  output [0:0] mem_1_mem_unit_w_rq_to_ram,
  output [31:0] mem_2_mem_unit_addr_to_ram,
  output [31:0] mem_2_mem_unit_data_in_to_ram,
  input [31:0] mem_2_mem_unit_data_out_from_ram,
  output [0:0] mem_2_mem_unit_w_rq_to_ram,
  output [31:0] mem_3_mem_unit_addr_to_ram,
  output [31:0] mem_3_mem_unit_data_in_to_ram,
  input [31:0] mem_3_mem_unit_data_out_from_ram,
  output [0:0] mem_3_mem_unit_w_rq_to_ram,
  output [31:0] mem_right_0_mem_unit_addr_to_ram,
  output [31:0] mem_right_0_mem_unit_data_in_to_ram,
  input [31:0] mem_right_0_mem_unit_data_out_from_ram,
  output [0:0] mem_right_0_mem_unit_w_rq_to_ram,
  output [31:0] mem_right_1_mem_unit_addr_to_ram,
  output [31:0] mem_right_1_mem_unit_data_in_to_ram,
  input [31:0] mem_right_1_mem_unit_data_out_from_ram,
  output [0:0] mem_right_1_mem_unit_w_rq_to_ram,
  output [31:0] mem_right_2_mem_unit_addr_to_ram,
  output [31:0] mem_right_2_mem_unit_data_in_to_ram,
  input [31:0] mem_right_2_mem_unit_data_out_from_ram,
  output [0:0] mem_right_2_mem_unit_w_rq_to_ram,
  output [31:0] mem_right_3_mem_unit_addr_to_ram,
  output [31:0] mem_right_3_mem_unit_data_in_to_ram,
  input [31:0] mem_right_3_mem_unit_data_out_from_ram,
  output [0:0] mem_right_3_mem_unit_w_rq_to_ram
);
  //Wire declarations for instance 'context_cell' (Module contextcell_U1)
  wire  context_cell__CGRA_Clock;
  wire  context_cell__CGRA_Enable;
  wire  context_cell__CGRA_Reset;
  wire  context_cell__ConfigIn;
  wire  context_cell__ConfigOut;
  wire  context_cell__Config_Clock;
  wire  context_cell__Config_Reset;
  wire [1:0] context_cell__Context_Used;
  contextcell_U1 context_cell(
    .CGRA_Clock(context_cell__CGRA_Clock),
    .CGRA_Enable(context_cell__CGRA_Enable),
    .CGRA_Reset(context_cell__CGRA_Reset),
    .ConfigIn(context_cell__ConfigIn),
    .ConfigOut(context_cell__ConfigOut),
    .Config_Clock(context_cell__Config_Clock),
    .Config_Reset(context_cell__Config_Reset),
    .Context_Used(context_cell__Context_Used)
  );

  //Wire declarations for instance 'context_counter_io_bottom_0' (Module cgrame_contextcounter)
  wire  context_counter_io_bottom_0__CGRA_Clock;
  wire  context_counter_io_bottom_0__CGRA_Enable;
  wire  context_counter_io_bottom_0__CGRA_Reset;
  wire [1:0] context_counter_io_bottom_0__Context;
  wire [1:0] context_counter_io_bottom_0__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_io_bottom_0(
    .CGRA_Clock(context_counter_io_bottom_0__CGRA_Clock),
    .CGRA_Enable(context_counter_io_bottom_0__CGRA_Enable),
    .CGRA_Reset(context_counter_io_bottom_0__CGRA_Reset),
    .Context(context_counter_io_bottom_0__Context),
    .Context_Used(context_counter_io_bottom_0__Context_Used)
  );

  //Wire declarations for instance 'context_counter_io_bottom_1' (Module cgrame_contextcounter)
  wire  context_counter_io_bottom_1__CGRA_Clock;
  wire  context_counter_io_bottom_1__CGRA_Enable;
  wire  context_counter_io_bottom_1__CGRA_Reset;
  wire [1:0] context_counter_io_bottom_1__Context;
  wire [1:0] context_counter_io_bottom_1__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_io_bottom_1(
    .CGRA_Clock(context_counter_io_bottom_1__CGRA_Clock),
    .CGRA_Enable(context_counter_io_bottom_1__CGRA_Enable),
    .CGRA_Reset(context_counter_io_bottom_1__CGRA_Reset),
    .Context(context_counter_io_bottom_1__Context),
    .Context_Used(context_counter_io_bottom_1__Context_Used)
  );

  //Wire declarations for instance 'context_counter_io_bottom_2' (Module cgrame_contextcounter)
  wire  context_counter_io_bottom_2__CGRA_Clock;
  wire  context_counter_io_bottom_2__CGRA_Enable;
  wire  context_counter_io_bottom_2__CGRA_Reset;
  wire [1:0] context_counter_io_bottom_2__Context;
  wire [1:0] context_counter_io_bottom_2__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_io_bottom_2(
    .CGRA_Clock(context_counter_io_bottom_2__CGRA_Clock),
    .CGRA_Enable(context_counter_io_bottom_2__CGRA_Enable),
    .CGRA_Reset(context_counter_io_bottom_2__CGRA_Reset),
    .Context(context_counter_io_bottom_2__Context),
    .Context_Used(context_counter_io_bottom_2__Context_Used)
  );

  //Wire declarations for instance 'context_counter_io_bottom_3' (Module cgrame_contextcounter)
  wire  context_counter_io_bottom_3__CGRA_Clock;
  wire  context_counter_io_bottom_3__CGRA_Enable;
  wire  context_counter_io_bottom_3__CGRA_Reset;
  wire [1:0] context_counter_io_bottom_3__Context;
  wire [1:0] context_counter_io_bottom_3__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_io_bottom_3(
    .CGRA_Clock(context_counter_io_bottom_3__CGRA_Clock),
    .CGRA_Enable(context_counter_io_bottom_3__CGRA_Enable),
    .CGRA_Reset(context_counter_io_bottom_3__CGRA_Reset),
    .Context(context_counter_io_bottom_3__Context),
    .Context_Used(context_counter_io_bottom_3__Context_Used)
  );

  //Wire declarations for instance 'context_counter_io_top_0' (Module cgrame_contextcounter)
  wire  context_counter_io_top_0__CGRA_Clock;
  wire  context_counter_io_top_0__CGRA_Enable;
  wire  context_counter_io_top_0__CGRA_Reset;
  wire [1:0] context_counter_io_top_0__Context;
  wire [1:0] context_counter_io_top_0__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_io_top_0(
    .CGRA_Clock(context_counter_io_top_0__CGRA_Clock),
    .CGRA_Enable(context_counter_io_top_0__CGRA_Enable),
    .CGRA_Reset(context_counter_io_top_0__CGRA_Reset),
    .Context(context_counter_io_top_0__Context),
    .Context_Used(context_counter_io_top_0__Context_Used)
  );

  //Wire declarations for instance 'context_counter_io_top_1' (Module cgrame_contextcounter)
  wire  context_counter_io_top_1__CGRA_Clock;
  wire  context_counter_io_top_1__CGRA_Enable;
  wire  context_counter_io_top_1__CGRA_Reset;
  wire [1:0] context_counter_io_top_1__Context;
  wire [1:0] context_counter_io_top_1__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_io_top_1(
    .CGRA_Clock(context_counter_io_top_1__CGRA_Clock),
    .CGRA_Enable(context_counter_io_top_1__CGRA_Enable),
    .CGRA_Reset(context_counter_io_top_1__CGRA_Reset),
    .Context(context_counter_io_top_1__Context),
    .Context_Used(context_counter_io_top_1__Context_Used)
  );

  //Wire declarations for instance 'context_counter_io_top_2' (Module cgrame_contextcounter)
  wire  context_counter_io_top_2__CGRA_Clock;
  wire  context_counter_io_top_2__CGRA_Enable;
  wire  context_counter_io_top_2__CGRA_Reset;
  wire [1:0] context_counter_io_top_2__Context;
  wire [1:0] context_counter_io_top_2__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_io_top_2(
    .CGRA_Clock(context_counter_io_top_2__CGRA_Clock),
    .CGRA_Enable(context_counter_io_top_2__CGRA_Enable),
    .CGRA_Reset(context_counter_io_top_2__CGRA_Reset),
    .Context(context_counter_io_top_2__Context),
    .Context_Used(context_counter_io_top_2__Context_Used)
  );

  //Wire declarations for instance 'context_counter_io_top_3' (Module cgrame_contextcounter)
  wire  context_counter_io_top_3__CGRA_Clock;
  wire  context_counter_io_top_3__CGRA_Enable;
  wire  context_counter_io_top_3__CGRA_Reset;
  wire [1:0] context_counter_io_top_3__Context;
  wire [1:0] context_counter_io_top_3__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_io_top_3(
    .CGRA_Clock(context_counter_io_top_3__CGRA_Clock),
    .CGRA_Enable(context_counter_io_top_3__CGRA_Enable),
    .CGRA_Reset(context_counter_io_top_3__CGRA_Reset),
    .Context(context_counter_io_top_3__Context),
    .Context_Used(context_counter_io_top_3__Context_Used)
  );

  //Wire declarations for instance 'context_counter_mem_0' (Module cgrame_contextcounter)
  wire  context_counter_mem_0__CGRA_Clock;
  wire  context_counter_mem_0__CGRA_Enable;
  wire  context_counter_mem_0__CGRA_Reset;
  wire [1:0] context_counter_mem_0__Context;
  wire [1:0] context_counter_mem_0__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_mem_0(
    .CGRA_Clock(context_counter_mem_0__CGRA_Clock),
    .CGRA_Enable(context_counter_mem_0__CGRA_Enable),
    .CGRA_Reset(context_counter_mem_0__CGRA_Reset),
    .Context(context_counter_mem_0__Context),
    .Context_Used(context_counter_mem_0__Context_Used)
  );

  //Wire declarations for instance 'context_counter_mem_1' (Module cgrame_contextcounter)
  wire  context_counter_mem_1__CGRA_Clock;
  wire  context_counter_mem_1__CGRA_Enable;
  wire  context_counter_mem_1__CGRA_Reset;
  wire [1:0] context_counter_mem_1__Context;
  wire [1:0] context_counter_mem_1__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_mem_1(
    .CGRA_Clock(context_counter_mem_1__CGRA_Clock),
    .CGRA_Enable(context_counter_mem_1__CGRA_Enable),
    .CGRA_Reset(context_counter_mem_1__CGRA_Reset),
    .Context(context_counter_mem_1__Context),
    .Context_Used(context_counter_mem_1__Context_Used)
  );

  //Wire declarations for instance 'context_counter_mem_2' (Module cgrame_contextcounter)
  wire  context_counter_mem_2__CGRA_Clock;
  wire  context_counter_mem_2__CGRA_Enable;
  wire  context_counter_mem_2__CGRA_Reset;
  wire [1:0] context_counter_mem_2__Context;
  wire [1:0] context_counter_mem_2__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_mem_2(
    .CGRA_Clock(context_counter_mem_2__CGRA_Clock),
    .CGRA_Enable(context_counter_mem_2__CGRA_Enable),
    .CGRA_Reset(context_counter_mem_2__CGRA_Reset),
    .Context(context_counter_mem_2__Context),
    .Context_Used(context_counter_mem_2__Context_Used)
  );

  //Wire declarations for instance 'context_counter_mem_3' (Module cgrame_contextcounter)
  wire  context_counter_mem_3__CGRA_Clock;
  wire  context_counter_mem_3__CGRA_Enable;
  wire  context_counter_mem_3__CGRA_Reset;
  wire [1:0] context_counter_mem_3__Context;
  wire [1:0] context_counter_mem_3__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_mem_3(
    .CGRA_Clock(context_counter_mem_3__CGRA_Clock),
    .CGRA_Enable(context_counter_mem_3__CGRA_Enable),
    .CGRA_Reset(context_counter_mem_3__CGRA_Reset),
    .Context(context_counter_mem_3__Context),
    .Context_Used(context_counter_mem_3__Context_Used)
  );

  //Wire declarations for instance 'context_counter_mem_right_0' (Module cgrame_contextcounter)
  wire  context_counter_mem_right_0__CGRA_Clock;
  wire  context_counter_mem_right_0__CGRA_Enable;
  wire  context_counter_mem_right_0__CGRA_Reset;
  wire [1:0] context_counter_mem_right_0__Context;
  wire [1:0] context_counter_mem_right_0__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_mem_right_0(
    .CGRA_Clock(context_counter_mem_right_0__CGRA_Clock),
    .CGRA_Enable(context_counter_mem_right_0__CGRA_Enable),
    .CGRA_Reset(context_counter_mem_right_0__CGRA_Reset),
    .Context(context_counter_mem_right_0__Context),
    .Context_Used(context_counter_mem_right_0__Context_Used)
  );

  //Wire declarations for instance 'context_counter_mem_right_1' (Module cgrame_contextcounter)
  wire  context_counter_mem_right_1__CGRA_Clock;
  wire  context_counter_mem_right_1__CGRA_Enable;
  wire  context_counter_mem_right_1__CGRA_Reset;
  wire [1:0] context_counter_mem_right_1__Context;
  wire [1:0] context_counter_mem_right_1__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_mem_right_1(
    .CGRA_Clock(context_counter_mem_right_1__CGRA_Clock),
    .CGRA_Enable(context_counter_mem_right_1__CGRA_Enable),
    .CGRA_Reset(context_counter_mem_right_1__CGRA_Reset),
    .Context(context_counter_mem_right_1__Context),
    .Context_Used(context_counter_mem_right_1__Context_Used)
  );

  //Wire declarations for instance 'context_counter_mem_right_2' (Module cgrame_contextcounter)
  wire  context_counter_mem_right_2__CGRA_Clock;
  wire  context_counter_mem_right_2__CGRA_Enable;
  wire  context_counter_mem_right_2__CGRA_Reset;
  wire [1:0] context_counter_mem_right_2__Context;
  wire [1:0] context_counter_mem_right_2__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_mem_right_2(
    .CGRA_Clock(context_counter_mem_right_2__CGRA_Clock),
    .CGRA_Enable(context_counter_mem_right_2__CGRA_Enable),
    .CGRA_Reset(context_counter_mem_right_2__CGRA_Reset),
    .Context(context_counter_mem_right_2__Context),
    .Context_Used(context_counter_mem_right_2__Context_Used)
  );

  //Wire declarations for instance 'context_counter_mem_right_3' (Module cgrame_contextcounter)
  wire  context_counter_mem_right_3__CGRA_Clock;
  wire  context_counter_mem_right_3__CGRA_Enable;
  wire  context_counter_mem_right_3__CGRA_Reset;
  wire [1:0] context_counter_mem_right_3__Context;
  wire [1:0] context_counter_mem_right_3__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_mem_right_3(
    .CGRA_Clock(context_counter_mem_right_3__CGRA_Clock),
    .CGRA_Enable(context_counter_mem_right_3__CGRA_Enable),
    .CGRA_Reset(context_counter_mem_right_3__CGRA_Reset),
    .Context(context_counter_mem_right_3__Context),
    .Context_Used(context_counter_mem_right_3__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c0_r0' (Module cgrame_contextcounter)
  wire  context_counter_pe_c0_r0__CGRA_Clock;
  wire  context_counter_pe_c0_r0__CGRA_Enable;
  wire  context_counter_pe_c0_r0__CGRA_Reset;
  wire [1:0] context_counter_pe_c0_r0__Context;
  wire [1:0] context_counter_pe_c0_r0__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c0_r0(
    .CGRA_Clock(context_counter_pe_c0_r0__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c0_r0__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c0_r0__CGRA_Reset),
    .Context(context_counter_pe_c0_r0__Context),
    .Context_Used(context_counter_pe_c0_r0__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c0_r1' (Module cgrame_contextcounter)
  wire  context_counter_pe_c0_r1__CGRA_Clock;
  wire  context_counter_pe_c0_r1__CGRA_Enable;
  wire  context_counter_pe_c0_r1__CGRA_Reset;
  wire [1:0] context_counter_pe_c0_r1__Context;
  wire [1:0] context_counter_pe_c0_r1__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c0_r1(
    .CGRA_Clock(context_counter_pe_c0_r1__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c0_r1__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c0_r1__CGRA_Reset),
    .Context(context_counter_pe_c0_r1__Context),
    .Context_Used(context_counter_pe_c0_r1__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c0_r2' (Module cgrame_contextcounter)
  wire  context_counter_pe_c0_r2__CGRA_Clock;
  wire  context_counter_pe_c0_r2__CGRA_Enable;
  wire  context_counter_pe_c0_r2__CGRA_Reset;
  wire [1:0] context_counter_pe_c0_r2__Context;
  wire [1:0] context_counter_pe_c0_r2__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c0_r2(
    .CGRA_Clock(context_counter_pe_c0_r2__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c0_r2__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c0_r2__CGRA_Reset),
    .Context(context_counter_pe_c0_r2__Context),
    .Context_Used(context_counter_pe_c0_r2__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c0_r3' (Module cgrame_contextcounter)
  wire  context_counter_pe_c0_r3__CGRA_Clock;
  wire  context_counter_pe_c0_r3__CGRA_Enable;
  wire  context_counter_pe_c0_r3__CGRA_Reset;
  wire [1:0] context_counter_pe_c0_r3__Context;
  wire [1:0] context_counter_pe_c0_r3__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c0_r3(
    .CGRA_Clock(context_counter_pe_c0_r3__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c0_r3__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c0_r3__CGRA_Reset),
    .Context(context_counter_pe_c0_r3__Context),
    .Context_Used(context_counter_pe_c0_r3__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c1_r0' (Module cgrame_contextcounter)
  wire  context_counter_pe_c1_r0__CGRA_Clock;
  wire  context_counter_pe_c1_r0__CGRA_Enable;
  wire  context_counter_pe_c1_r0__CGRA_Reset;
  wire [1:0] context_counter_pe_c1_r0__Context;
  wire [1:0] context_counter_pe_c1_r0__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c1_r0(
    .CGRA_Clock(context_counter_pe_c1_r0__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c1_r0__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c1_r0__CGRA_Reset),
    .Context(context_counter_pe_c1_r0__Context),
    .Context_Used(context_counter_pe_c1_r0__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c1_r1' (Module cgrame_contextcounter)
  wire  context_counter_pe_c1_r1__CGRA_Clock;
  wire  context_counter_pe_c1_r1__CGRA_Enable;
  wire  context_counter_pe_c1_r1__CGRA_Reset;
  wire [1:0] context_counter_pe_c1_r1__Context;
  wire [1:0] context_counter_pe_c1_r1__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c1_r1(
    .CGRA_Clock(context_counter_pe_c1_r1__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c1_r1__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c1_r1__CGRA_Reset),
    .Context(context_counter_pe_c1_r1__Context),
    .Context_Used(context_counter_pe_c1_r1__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c1_r2' (Module cgrame_contextcounter)
  wire  context_counter_pe_c1_r2__CGRA_Clock;
  wire  context_counter_pe_c1_r2__CGRA_Enable;
  wire  context_counter_pe_c1_r2__CGRA_Reset;
  wire [1:0] context_counter_pe_c1_r2__Context;
  wire [1:0] context_counter_pe_c1_r2__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c1_r2(
    .CGRA_Clock(context_counter_pe_c1_r2__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c1_r2__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c1_r2__CGRA_Reset),
    .Context(context_counter_pe_c1_r2__Context),
    .Context_Used(context_counter_pe_c1_r2__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c1_r3' (Module cgrame_contextcounter)
  wire  context_counter_pe_c1_r3__CGRA_Clock;
  wire  context_counter_pe_c1_r3__CGRA_Enable;
  wire  context_counter_pe_c1_r3__CGRA_Reset;
  wire [1:0] context_counter_pe_c1_r3__Context;
  wire [1:0] context_counter_pe_c1_r3__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c1_r3(
    .CGRA_Clock(context_counter_pe_c1_r3__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c1_r3__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c1_r3__CGRA_Reset),
    .Context(context_counter_pe_c1_r3__Context),
    .Context_Used(context_counter_pe_c1_r3__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c2_r0' (Module cgrame_contextcounter)
  wire  context_counter_pe_c2_r0__CGRA_Clock;
  wire  context_counter_pe_c2_r0__CGRA_Enable;
  wire  context_counter_pe_c2_r0__CGRA_Reset;
  wire [1:0] context_counter_pe_c2_r0__Context;
  wire [1:0] context_counter_pe_c2_r0__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c2_r0(
    .CGRA_Clock(context_counter_pe_c2_r0__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c2_r0__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c2_r0__CGRA_Reset),
    .Context(context_counter_pe_c2_r0__Context),
    .Context_Used(context_counter_pe_c2_r0__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c2_r1' (Module cgrame_contextcounter)
  wire  context_counter_pe_c2_r1__CGRA_Clock;
  wire  context_counter_pe_c2_r1__CGRA_Enable;
  wire  context_counter_pe_c2_r1__CGRA_Reset;
  wire [1:0] context_counter_pe_c2_r1__Context;
  wire [1:0] context_counter_pe_c2_r1__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c2_r1(
    .CGRA_Clock(context_counter_pe_c2_r1__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c2_r1__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c2_r1__CGRA_Reset),
    .Context(context_counter_pe_c2_r1__Context),
    .Context_Used(context_counter_pe_c2_r1__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c2_r2' (Module cgrame_contextcounter)
  wire  context_counter_pe_c2_r2__CGRA_Clock;
  wire  context_counter_pe_c2_r2__CGRA_Enable;
  wire  context_counter_pe_c2_r2__CGRA_Reset;
  wire [1:0] context_counter_pe_c2_r2__Context;
  wire [1:0] context_counter_pe_c2_r2__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c2_r2(
    .CGRA_Clock(context_counter_pe_c2_r2__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c2_r2__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c2_r2__CGRA_Reset),
    .Context(context_counter_pe_c2_r2__Context),
    .Context_Used(context_counter_pe_c2_r2__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c2_r3' (Module cgrame_contextcounter)
  wire  context_counter_pe_c2_r3__CGRA_Clock;
  wire  context_counter_pe_c2_r3__CGRA_Enable;
  wire  context_counter_pe_c2_r3__CGRA_Reset;
  wire [1:0] context_counter_pe_c2_r3__Context;
  wire [1:0] context_counter_pe_c2_r3__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c2_r3(
    .CGRA_Clock(context_counter_pe_c2_r3__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c2_r3__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c2_r3__CGRA_Reset),
    .Context(context_counter_pe_c2_r3__Context),
    .Context_Used(context_counter_pe_c2_r3__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c3_r0' (Module cgrame_contextcounter)
  wire  context_counter_pe_c3_r0__CGRA_Clock;
  wire  context_counter_pe_c3_r0__CGRA_Enable;
  wire  context_counter_pe_c3_r0__CGRA_Reset;
  wire [1:0] context_counter_pe_c3_r0__Context;
  wire [1:0] context_counter_pe_c3_r0__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c3_r0(
    .CGRA_Clock(context_counter_pe_c3_r0__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c3_r0__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c3_r0__CGRA_Reset),
    .Context(context_counter_pe_c3_r0__Context),
    .Context_Used(context_counter_pe_c3_r0__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c3_r1' (Module cgrame_contextcounter)
  wire  context_counter_pe_c3_r1__CGRA_Clock;
  wire  context_counter_pe_c3_r1__CGRA_Enable;
  wire  context_counter_pe_c3_r1__CGRA_Reset;
  wire [1:0] context_counter_pe_c3_r1__Context;
  wire [1:0] context_counter_pe_c3_r1__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c3_r1(
    .CGRA_Clock(context_counter_pe_c3_r1__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c3_r1__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c3_r1__CGRA_Reset),
    .Context(context_counter_pe_c3_r1__Context),
    .Context_Used(context_counter_pe_c3_r1__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c3_r2' (Module cgrame_contextcounter)
  wire  context_counter_pe_c3_r2__CGRA_Clock;
  wire  context_counter_pe_c3_r2__CGRA_Enable;
  wire  context_counter_pe_c3_r2__CGRA_Reset;
  wire [1:0] context_counter_pe_c3_r2__Context;
  wire [1:0] context_counter_pe_c3_r2__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c3_r2(
    .CGRA_Clock(context_counter_pe_c3_r2__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c3_r2__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c3_r2__CGRA_Reset),
    .Context(context_counter_pe_c3_r2__Context),
    .Context_Used(context_counter_pe_c3_r2__Context_Used)
  );

  //Wire declarations for instance 'context_counter_pe_c3_r3' (Module cgrame_contextcounter)
  wire  context_counter_pe_c3_r3__CGRA_Clock;
  wire  context_counter_pe_c3_r3__CGRA_Enable;
  wire  context_counter_pe_c3_r3__CGRA_Reset;
  wire [1:0] context_counter_pe_c3_r3__Context;
  wire [1:0] context_counter_pe_c3_r3__Context_Used;
  cgrame_contextcounter #(.contexts(3),.size(0)) context_counter_pe_c3_r3(
    .CGRA_Clock(context_counter_pe_c3_r3__CGRA_Clock),
    .CGRA_Enable(context_counter_pe_c3_r3__CGRA_Enable),
    .CGRA_Reset(context_counter_pe_c3_r3__CGRA_Reset),
    .Context(context_counter_pe_c3_r3__Context),
    .Context_Used(context_counter_pe_c3_r3__Context_Used)
  );

  //Wire declarations for instance 'io_bottom_0' (Module io_32b_U3)
  wire  io_bottom_0__CGRA_Clock;
  wire  io_bottom_0__CGRA_Enable;
  wire  io_bottom_0__CGRA_Reset;
  wire  io_bottom_0__ConfigIn;
  wire  io_bottom_0__ConfigOut;
  wire  io_bottom_0__Config_Clock;
  wire  io_bottom_0__Config_Reset;
  wire [1:0] io_bottom_0__Context;
  wire [31:0] io_bottom_0__IOPin_bidir_in;
  wire [31:0] io_bottom_0__IOPin_bidir_out;
  wire [31:0] io_bottom_0__in;
  wire [31:0] io_bottom_0__out;
  io_32b_U3 io_bottom_0(
    .CGRA_Clock(io_bottom_0__CGRA_Clock),
    .CGRA_Enable(io_bottom_0__CGRA_Enable),
    .CGRA_Reset(io_bottom_0__CGRA_Reset),
    .ConfigIn(io_bottom_0__ConfigIn),
    .ConfigOut(io_bottom_0__ConfigOut),
    .Config_Clock(io_bottom_0__Config_Clock),
    .Config_Reset(io_bottom_0__Config_Reset),
    .Context(io_bottom_0__Context),
    .IOPin_bidir_in(io_bottom_0__IOPin_bidir_in),
    .IOPin_bidir_out(io_bottom_0__IOPin_bidir_out),
    .in(io_bottom_0__in),
    .out(io_bottom_0__out)
  );

  //Wire declarations for instance 'io_bottom_1' (Module io_32b_U3)
  wire  io_bottom_1__CGRA_Clock;
  wire  io_bottom_1__CGRA_Enable;
  wire  io_bottom_1__CGRA_Reset;
  wire  io_bottom_1__ConfigIn;
  wire  io_bottom_1__ConfigOut;
  wire  io_bottom_1__Config_Clock;
  wire  io_bottom_1__Config_Reset;
  wire [1:0] io_bottom_1__Context;
  wire [31:0] io_bottom_1__IOPin_bidir_in;
  wire [31:0] io_bottom_1__IOPin_bidir_out;
  wire [31:0] io_bottom_1__in;
  wire [31:0] io_bottom_1__out;
  io_32b_U3 io_bottom_1(
    .CGRA_Clock(io_bottom_1__CGRA_Clock),
    .CGRA_Enable(io_bottom_1__CGRA_Enable),
    .CGRA_Reset(io_bottom_1__CGRA_Reset),
    .ConfigIn(io_bottom_1__ConfigIn),
    .ConfigOut(io_bottom_1__ConfigOut),
    .Config_Clock(io_bottom_1__Config_Clock),
    .Config_Reset(io_bottom_1__Config_Reset),
    .Context(io_bottom_1__Context),
    .IOPin_bidir_in(io_bottom_1__IOPin_bidir_in),
    .IOPin_bidir_out(io_bottom_1__IOPin_bidir_out),
    .in(io_bottom_1__in),
    .out(io_bottom_1__out)
  );

  //Wire declarations for instance 'io_bottom_2' (Module io_32b_U3)
  wire  io_bottom_2__CGRA_Clock;
  wire  io_bottom_2__CGRA_Enable;
  wire  io_bottom_2__CGRA_Reset;
  wire  io_bottom_2__ConfigIn;
  wire  io_bottom_2__ConfigOut;
  wire  io_bottom_2__Config_Clock;
  wire  io_bottom_2__Config_Reset;
  wire [1:0] io_bottom_2__Context;
  wire [31:0] io_bottom_2__IOPin_bidir_in;
  wire [31:0] io_bottom_2__IOPin_bidir_out;
  wire [31:0] io_bottom_2__in;
  wire [31:0] io_bottom_2__out;
  io_32b_U3 io_bottom_2(
    .CGRA_Clock(io_bottom_2__CGRA_Clock),
    .CGRA_Enable(io_bottom_2__CGRA_Enable),
    .CGRA_Reset(io_bottom_2__CGRA_Reset),
    .ConfigIn(io_bottom_2__ConfigIn),
    .ConfigOut(io_bottom_2__ConfigOut),
    .Config_Clock(io_bottom_2__Config_Clock),
    .Config_Reset(io_bottom_2__Config_Reset),
    .Context(io_bottom_2__Context),
    .IOPin_bidir_in(io_bottom_2__IOPin_bidir_in),
    .IOPin_bidir_out(io_bottom_2__IOPin_bidir_out),
    .in(io_bottom_2__in),
    .out(io_bottom_2__out)
  );

  //Wire declarations for instance 'io_bottom_3' (Module io_32b_U3)
  wire  io_bottom_3__CGRA_Clock;
  wire  io_bottom_3__CGRA_Enable;
  wire  io_bottom_3__CGRA_Reset;
  wire  io_bottom_3__ConfigIn;
  wire  io_bottom_3__ConfigOut;
  wire  io_bottom_3__Config_Clock;
  wire  io_bottom_3__Config_Reset;
  wire [1:0] io_bottom_3__Context;
  wire [31:0] io_bottom_3__IOPin_bidir_in;
  wire [31:0] io_bottom_3__IOPin_bidir_out;
  wire [31:0] io_bottom_3__in;
  wire [31:0] io_bottom_3__out;
  io_32b_U3 io_bottom_3(
    .CGRA_Clock(io_bottom_3__CGRA_Clock),
    .CGRA_Enable(io_bottom_3__CGRA_Enable),
    .CGRA_Reset(io_bottom_3__CGRA_Reset),
    .ConfigIn(io_bottom_3__ConfigIn),
    .ConfigOut(io_bottom_3__ConfigOut),
    .Config_Clock(io_bottom_3__Config_Clock),
    .Config_Reset(io_bottom_3__Config_Reset),
    .Context(io_bottom_3__Context),
    .IOPin_bidir_in(io_bottom_3__IOPin_bidir_in),
    .IOPin_bidir_out(io_bottom_3__IOPin_bidir_out),
    .in(io_bottom_3__in),
    .out(io_bottom_3__out)
  );

  //Wire declarations for instance 'io_top_0' (Module io_32b_U3)
  wire  io_top_0__CGRA_Clock;
  wire  io_top_0__CGRA_Enable;
  wire  io_top_0__CGRA_Reset;
  wire  io_top_0__ConfigIn;
  wire  io_top_0__ConfigOut;
  wire  io_top_0__Config_Clock;
  wire  io_top_0__Config_Reset;
  wire [1:0] io_top_0__Context;
  wire [31:0] io_top_0__IOPin_bidir_in;
  wire [31:0] io_top_0__IOPin_bidir_out;
  wire [31:0] io_top_0__in;
  wire [31:0] io_top_0__out;
  io_32b_U3 io_top_0(
    .CGRA_Clock(io_top_0__CGRA_Clock),
    .CGRA_Enable(io_top_0__CGRA_Enable),
    .CGRA_Reset(io_top_0__CGRA_Reset),
    .ConfigIn(io_top_0__ConfigIn),
    .ConfigOut(io_top_0__ConfigOut),
    .Config_Clock(io_top_0__Config_Clock),
    .Config_Reset(io_top_0__Config_Reset),
    .Context(io_top_0__Context),
    .IOPin_bidir_in(io_top_0__IOPin_bidir_in),
    .IOPin_bidir_out(io_top_0__IOPin_bidir_out),
    .in(io_top_0__in),
    .out(io_top_0__out)
  );

  //Wire declarations for instance 'io_top_1' (Module io_32b_U3)
  wire  io_top_1__CGRA_Clock;
  wire  io_top_1__CGRA_Enable;
  wire  io_top_1__CGRA_Reset;
  wire  io_top_1__ConfigIn;
  wire  io_top_1__ConfigOut;
  wire  io_top_1__Config_Clock;
  wire  io_top_1__Config_Reset;
  wire [1:0] io_top_1__Context;
  wire [31:0] io_top_1__IOPin_bidir_in;
  wire [31:0] io_top_1__IOPin_bidir_out;
  wire [31:0] io_top_1__in;
  wire [31:0] io_top_1__out;
  io_32b_U3 io_top_1(
    .CGRA_Clock(io_top_1__CGRA_Clock),
    .CGRA_Enable(io_top_1__CGRA_Enable),
    .CGRA_Reset(io_top_1__CGRA_Reset),
    .ConfigIn(io_top_1__ConfigIn),
    .ConfigOut(io_top_1__ConfigOut),
    .Config_Clock(io_top_1__Config_Clock),
    .Config_Reset(io_top_1__Config_Reset),
    .Context(io_top_1__Context),
    .IOPin_bidir_in(io_top_1__IOPin_bidir_in),
    .IOPin_bidir_out(io_top_1__IOPin_bidir_out),
    .in(io_top_1__in),
    .out(io_top_1__out)
  );

  //Wire declarations for instance 'io_top_2' (Module io_32b_U3)
  wire  io_top_2__CGRA_Clock;
  wire  io_top_2__CGRA_Enable;
  wire  io_top_2__CGRA_Reset;
  wire  io_top_2__ConfigIn;
  wire  io_top_2__ConfigOut;
  wire  io_top_2__Config_Clock;
  wire  io_top_2__Config_Reset;
  wire [1:0] io_top_2__Context;
  wire [31:0] io_top_2__IOPin_bidir_in;
  wire [31:0] io_top_2__IOPin_bidir_out;
  wire [31:0] io_top_2__in;
  wire [31:0] io_top_2__out;
  io_32b_U3 io_top_2(
    .CGRA_Clock(io_top_2__CGRA_Clock),
    .CGRA_Enable(io_top_2__CGRA_Enable),
    .CGRA_Reset(io_top_2__CGRA_Reset),
    .ConfigIn(io_top_2__ConfigIn),
    .ConfigOut(io_top_2__ConfigOut),
    .Config_Clock(io_top_2__Config_Clock),
    .Config_Reset(io_top_2__Config_Reset),
    .Context(io_top_2__Context),
    .IOPin_bidir_in(io_top_2__IOPin_bidir_in),
    .IOPin_bidir_out(io_top_2__IOPin_bidir_out),
    .in(io_top_2__in),
    .out(io_top_2__out)
  );

  //Wire declarations for instance 'io_top_3' (Module io_32b_U3)
  wire  io_top_3__CGRA_Clock;
  wire  io_top_3__CGRA_Enable;
  wire  io_top_3__CGRA_Reset;
  wire  io_top_3__ConfigIn;
  wire  io_top_3__ConfigOut;
  wire  io_top_3__Config_Clock;
  wire  io_top_3__Config_Reset;
  wire [1:0] io_top_3__Context;
  wire [31:0] io_top_3__IOPin_bidir_in;
  wire [31:0] io_top_3__IOPin_bidir_out;
  wire [31:0] io_top_3__in;
  wire [31:0] io_top_3__out;
  io_32b_U3 io_top_3(
    .CGRA_Clock(io_top_3__CGRA_Clock),
    .CGRA_Enable(io_top_3__CGRA_Enable),
    .CGRA_Reset(io_top_3__CGRA_Reset),
    .ConfigIn(io_top_3__ConfigIn),
    .ConfigOut(io_top_3__ConfigOut),
    .Config_Clock(io_top_3__Config_Clock),
    .Config_Reset(io_top_3__Config_Reset),
    .Context(io_top_3__Context),
    .IOPin_bidir_in(io_top_3__IOPin_bidir_in),
    .IOPin_bidir_out(io_top_3__IOPin_bidir_out),
    .in(io_top_3__in),
    .out(io_top_3__out)
  );

  //Wire declarations for instance 'mem_0' (Module memoryPort_4connect_32b_U4)
  wire  mem_0__CGRA_Clock;
  wire  mem_0__CGRA_Enable;
  wire  mem_0__CGRA_Reset;
  wire  mem_0__ConfigIn;
  wire  mem_0__ConfigOut;
  wire  mem_0__Config_Clock;
  wire  mem_0__Config_Reset;
  wire [1:0] mem_0__Context;
  wire [31:0] mem_0__in0;
  wire [31:0] mem_0__in1;
  wire [31:0] mem_0__in2;
  wire [31:0] mem_0__in3;
  wire [31:0] mem_0__mem_unit_addr_to_ram;
  wire [31:0] mem_0__mem_unit_data_in_to_ram;
  wire [31:0] mem_0__mem_unit_data_out_from_ram;
  wire [0:0] mem_0__mem_unit_w_rq_to_ram;
  wire [31:0] mem_0__out;
  memoryPort_4connect_32b_U4 mem_0(
    .CGRA_Clock(mem_0__CGRA_Clock),
    .CGRA_Enable(mem_0__CGRA_Enable),
    .CGRA_Reset(mem_0__CGRA_Reset),
    .ConfigIn(mem_0__ConfigIn),
    .ConfigOut(mem_0__ConfigOut),
    .Config_Clock(mem_0__Config_Clock),
    .Config_Reset(mem_0__Config_Reset),
    .Context(mem_0__Context),
    .in0(mem_0__in0),
    .in1(mem_0__in1),
    .in2(mem_0__in2),
    .in3(mem_0__in3),
    .mem_unit_addr_to_ram(mem_0__mem_unit_addr_to_ram),
    .mem_unit_data_in_to_ram(mem_0__mem_unit_data_in_to_ram),
    .mem_unit_data_out_from_ram(mem_0__mem_unit_data_out_from_ram),
    .mem_unit_w_rq_to_ram(mem_0__mem_unit_w_rq_to_ram),
    .out(mem_0__out)
  );

  //Wire declarations for instance 'mem_1' (Module memoryPort_4connect_32b_U4)
  wire  mem_1__CGRA_Clock;
  wire  mem_1__CGRA_Enable;
  wire  mem_1__CGRA_Reset;
  wire  mem_1__ConfigIn;
  wire  mem_1__ConfigOut;
  wire  mem_1__Config_Clock;
  wire  mem_1__Config_Reset;
  wire [1:0] mem_1__Context;
  wire [31:0] mem_1__in0;
  wire [31:0] mem_1__in1;
  wire [31:0] mem_1__in2;
  wire [31:0] mem_1__in3;
  wire [31:0] mem_1__mem_unit_addr_to_ram;
  wire [31:0] mem_1__mem_unit_data_in_to_ram;
  wire [31:0] mem_1__mem_unit_data_out_from_ram;
  wire [0:0] mem_1__mem_unit_w_rq_to_ram;
  wire [31:0] mem_1__out;
  memoryPort_4connect_32b_U4 mem_1(
    .CGRA_Clock(mem_1__CGRA_Clock),
    .CGRA_Enable(mem_1__CGRA_Enable),
    .CGRA_Reset(mem_1__CGRA_Reset),
    .ConfigIn(mem_1__ConfigIn),
    .ConfigOut(mem_1__ConfigOut),
    .Config_Clock(mem_1__Config_Clock),
    .Config_Reset(mem_1__Config_Reset),
    .Context(mem_1__Context),
    .in0(mem_1__in0),
    .in1(mem_1__in1),
    .in2(mem_1__in2),
    .in3(mem_1__in3),
    .mem_unit_addr_to_ram(mem_1__mem_unit_addr_to_ram),
    .mem_unit_data_in_to_ram(mem_1__mem_unit_data_in_to_ram),
    .mem_unit_data_out_from_ram(mem_1__mem_unit_data_out_from_ram),
    .mem_unit_w_rq_to_ram(mem_1__mem_unit_w_rq_to_ram),
    .out(mem_1__out)
  );

  //Wire declarations for instance 'mem_2' (Module memoryPort_4connect_32b_U4)
  wire  mem_2__CGRA_Clock;
  wire  mem_2__CGRA_Enable;
  wire  mem_2__CGRA_Reset;
  wire  mem_2__ConfigIn;
  wire  mem_2__ConfigOut;
  wire  mem_2__Config_Clock;
  wire  mem_2__Config_Reset;
  wire [1:0] mem_2__Context;
  wire [31:0] mem_2__in0;
  wire [31:0] mem_2__in1;
  wire [31:0] mem_2__in2;
  wire [31:0] mem_2__in3;
  wire [31:0] mem_2__mem_unit_addr_to_ram;
  wire [31:0] mem_2__mem_unit_data_in_to_ram;
  wire [31:0] mem_2__mem_unit_data_out_from_ram;
  wire [0:0] mem_2__mem_unit_w_rq_to_ram;
  wire [31:0] mem_2__out;
  memoryPort_4connect_32b_U4 mem_2(
    .CGRA_Clock(mem_2__CGRA_Clock),
    .CGRA_Enable(mem_2__CGRA_Enable),
    .CGRA_Reset(mem_2__CGRA_Reset),
    .ConfigIn(mem_2__ConfigIn),
    .ConfigOut(mem_2__ConfigOut),
    .Config_Clock(mem_2__Config_Clock),
    .Config_Reset(mem_2__Config_Reset),
    .Context(mem_2__Context),
    .in0(mem_2__in0),
    .in1(mem_2__in1),
    .in2(mem_2__in2),
    .in3(mem_2__in3),
    .mem_unit_addr_to_ram(mem_2__mem_unit_addr_to_ram),
    .mem_unit_data_in_to_ram(mem_2__mem_unit_data_in_to_ram),
    .mem_unit_data_out_from_ram(mem_2__mem_unit_data_out_from_ram),
    .mem_unit_w_rq_to_ram(mem_2__mem_unit_w_rq_to_ram),
    .out(mem_2__out)
  );

  //Wire declarations for instance 'mem_3' (Module memoryPort_4connect_32b_U4)
  wire  mem_3__CGRA_Clock;
  wire  mem_3__CGRA_Enable;
  wire  mem_3__CGRA_Reset;
  wire  mem_3__ConfigIn;
  wire  mem_3__ConfigOut;
  wire  mem_3__Config_Clock;
  wire  mem_3__Config_Reset;
  wire [1:0] mem_3__Context;
  wire [31:0] mem_3__in0;
  wire [31:0] mem_3__in1;
  wire [31:0] mem_3__in2;
  wire [31:0] mem_3__in3;
  wire [31:0] mem_3__mem_unit_addr_to_ram;
  wire [31:0] mem_3__mem_unit_data_in_to_ram;
  wire [31:0] mem_3__mem_unit_data_out_from_ram;
  wire [0:0] mem_3__mem_unit_w_rq_to_ram;
  wire [31:0] mem_3__out;
  memoryPort_4connect_32b_U4 mem_3(
    .CGRA_Clock(mem_3__CGRA_Clock),
    .CGRA_Enable(mem_3__CGRA_Enable),
    .CGRA_Reset(mem_3__CGRA_Reset),
    .ConfigIn(mem_3__ConfigIn),
    .ConfigOut(mem_3__ConfigOut),
    .Config_Clock(mem_3__Config_Clock),
    .Config_Reset(mem_3__Config_Reset),
    .Context(mem_3__Context),
    .in0(mem_3__in0),
    .in1(mem_3__in1),
    .in2(mem_3__in2),
    .in3(mem_3__in3),
    .mem_unit_addr_to_ram(mem_3__mem_unit_addr_to_ram),
    .mem_unit_data_in_to_ram(mem_3__mem_unit_data_in_to_ram),
    .mem_unit_data_out_from_ram(mem_3__mem_unit_data_out_from_ram),
    .mem_unit_w_rq_to_ram(mem_3__mem_unit_w_rq_to_ram),
    .out(mem_3__out)
  );

  //Wire declarations for instance 'mem_right_0' (Module memoryPort_4connect_32b_U4)
  wire  mem_right_0__CGRA_Clock;
  wire  mem_right_0__CGRA_Enable;
  wire  mem_right_0__CGRA_Reset;
  wire  mem_right_0__ConfigIn;
  wire  mem_right_0__ConfigOut;
  wire  mem_right_0__Config_Clock;
  wire  mem_right_0__Config_Reset;
  wire [1:0] mem_right_0__Context;
  wire [31:0] mem_right_0__in0;
  wire [31:0] mem_right_0__in1;
  wire [31:0] mem_right_0__in2;
  wire [31:0] mem_right_0__in3;
  wire [31:0] mem_right_0__mem_unit_addr_to_ram;
  wire [31:0] mem_right_0__mem_unit_data_in_to_ram;
  wire [31:0] mem_right_0__mem_unit_data_out_from_ram;
  wire [0:0] mem_right_0__mem_unit_w_rq_to_ram;
  wire [31:0] mem_right_0__out;
  memoryPort_4connect_32b_U4 mem_right_0(
    .CGRA_Clock(mem_right_0__CGRA_Clock),
    .CGRA_Enable(mem_right_0__CGRA_Enable),
    .CGRA_Reset(mem_right_0__CGRA_Reset),
    .ConfigIn(mem_right_0__ConfigIn),
    .ConfigOut(mem_right_0__ConfigOut),
    .Config_Clock(mem_right_0__Config_Clock),
    .Config_Reset(mem_right_0__Config_Reset),
    .Context(mem_right_0__Context),
    .in0(mem_right_0__in0),
    .in1(mem_right_0__in1),
    .in2(mem_right_0__in2),
    .in3(mem_right_0__in3),
    .mem_unit_addr_to_ram(mem_right_0__mem_unit_addr_to_ram),
    .mem_unit_data_in_to_ram(mem_right_0__mem_unit_data_in_to_ram),
    .mem_unit_data_out_from_ram(mem_right_0__mem_unit_data_out_from_ram),
    .mem_unit_w_rq_to_ram(mem_right_0__mem_unit_w_rq_to_ram),
    .out(mem_right_0__out)
  );

  //Wire declarations for instance 'mem_right_1' (Module memoryPort_4connect_32b_U4)
  wire  mem_right_1__CGRA_Clock;
  wire  mem_right_1__CGRA_Enable;
  wire  mem_right_1__CGRA_Reset;
  wire  mem_right_1__ConfigIn;
  wire  mem_right_1__ConfigOut;
  wire  mem_right_1__Config_Clock;
  wire  mem_right_1__Config_Reset;
  wire [1:0] mem_right_1__Context;
  wire [31:0] mem_right_1__in0;
  wire [31:0] mem_right_1__in1;
  wire [31:0] mem_right_1__in2;
  wire [31:0] mem_right_1__in3;
  wire [31:0] mem_right_1__mem_unit_addr_to_ram;
  wire [31:0] mem_right_1__mem_unit_data_in_to_ram;
  wire [31:0] mem_right_1__mem_unit_data_out_from_ram;
  wire [0:0] mem_right_1__mem_unit_w_rq_to_ram;
  wire [31:0] mem_right_1__out;
  memoryPort_4connect_32b_U4 mem_right_1(
    .CGRA_Clock(mem_right_1__CGRA_Clock),
    .CGRA_Enable(mem_right_1__CGRA_Enable),
    .CGRA_Reset(mem_right_1__CGRA_Reset),
    .ConfigIn(mem_right_1__ConfigIn),
    .ConfigOut(mem_right_1__ConfigOut),
    .Config_Clock(mem_right_1__Config_Clock),
    .Config_Reset(mem_right_1__Config_Reset),
    .Context(mem_right_1__Context),
    .in0(mem_right_1__in0),
    .in1(mem_right_1__in1),
    .in2(mem_right_1__in2),
    .in3(mem_right_1__in3),
    .mem_unit_addr_to_ram(mem_right_1__mem_unit_addr_to_ram),
    .mem_unit_data_in_to_ram(mem_right_1__mem_unit_data_in_to_ram),
    .mem_unit_data_out_from_ram(mem_right_1__mem_unit_data_out_from_ram),
    .mem_unit_w_rq_to_ram(mem_right_1__mem_unit_w_rq_to_ram),
    .out(mem_right_1__out)
  );

  //Wire declarations for instance 'mem_right_2' (Module memoryPort_4connect_32b_U4)
  wire  mem_right_2__CGRA_Clock;
  wire  mem_right_2__CGRA_Enable;
  wire  mem_right_2__CGRA_Reset;
  wire  mem_right_2__ConfigIn;
  wire  mem_right_2__ConfigOut;
  wire  mem_right_2__Config_Clock;
  wire  mem_right_2__Config_Reset;
  wire [1:0] mem_right_2__Context;
  wire [31:0] mem_right_2__in0;
  wire [31:0] mem_right_2__in1;
  wire [31:0] mem_right_2__in2;
  wire [31:0] mem_right_2__in3;
  wire [31:0] mem_right_2__mem_unit_addr_to_ram;
  wire [31:0] mem_right_2__mem_unit_data_in_to_ram;
  wire [31:0] mem_right_2__mem_unit_data_out_from_ram;
  wire [0:0] mem_right_2__mem_unit_w_rq_to_ram;
  wire [31:0] mem_right_2__out;
  memoryPort_4connect_32b_U4 mem_right_2(
    .CGRA_Clock(mem_right_2__CGRA_Clock),
    .CGRA_Enable(mem_right_2__CGRA_Enable),
    .CGRA_Reset(mem_right_2__CGRA_Reset),
    .ConfigIn(mem_right_2__ConfigIn),
    .ConfigOut(mem_right_2__ConfigOut),
    .Config_Clock(mem_right_2__Config_Clock),
    .Config_Reset(mem_right_2__Config_Reset),
    .Context(mem_right_2__Context),
    .in0(mem_right_2__in0),
    .in1(mem_right_2__in1),
    .in2(mem_right_2__in2),
    .in3(mem_right_2__in3),
    .mem_unit_addr_to_ram(mem_right_2__mem_unit_addr_to_ram),
    .mem_unit_data_in_to_ram(mem_right_2__mem_unit_data_in_to_ram),
    .mem_unit_data_out_from_ram(mem_right_2__mem_unit_data_out_from_ram),
    .mem_unit_w_rq_to_ram(mem_right_2__mem_unit_w_rq_to_ram),
    .out(mem_right_2__out)
  );

  //Wire declarations for instance 'mem_right_3' (Module memoryPort_4connect_32b_U4)
  wire  mem_right_3__CGRA_Clock;
  wire  mem_right_3__CGRA_Enable;
  wire  mem_right_3__CGRA_Reset;
  wire  mem_right_3__ConfigIn;
  wire  mem_right_3__ConfigOut;
  wire  mem_right_3__Config_Clock;
  wire  mem_right_3__Config_Reset;
  wire [1:0] mem_right_3__Context;
  wire [31:0] mem_right_3__in0;
  wire [31:0] mem_right_3__in1;
  wire [31:0] mem_right_3__in2;
  wire [31:0] mem_right_3__in3;
  wire [31:0] mem_right_3__mem_unit_addr_to_ram;
  wire [31:0] mem_right_3__mem_unit_data_in_to_ram;
  wire [31:0] mem_right_3__mem_unit_data_out_from_ram;
  wire [0:0] mem_right_3__mem_unit_w_rq_to_ram;
  wire [31:0] mem_right_3__out;
  memoryPort_4connect_32b_U4 mem_right_3(
    .CGRA_Clock(mem_right_3__CGRA_Clock),
    .CGRA_Enable(mem_right_3__CGRA_Enable),
    .CGRA_Reset(mem_right_3__CGRA_Reset),
    .ConfigIn(mem_right_3__ConfigIn),
    .ConfigOut(mem_right_3__ConfigOut),
    .Config_Clock(mem_right_3__Config_Clock),
    .Config_Reset(mem_right_3__Config_Reset),
    .Context(mem_right_3__Context),
    .in0(mem_right_3__in0),
    .in1(mem_right_3__in1),
    .in2(mem_right_3__in2),
    .in3(mem_right_3__in3),
    .mem_unit_addr_to_ram(mem_right_3__mem_unit_addr_to_ram),
    .mem_unit_data_in_to_ram(mem_right_3__mem_unit_data_in_to_ram),
    .mem_unit_data_out_from_ram(mem_right_3__mem_unit_data_out_from_ram),
    .mem_unit_w_rq_to_ram(mem_right_3__mem_unit_w_rq_to_ram),
    .out(mem_right_3__out)
  );

  //Wire declarations for instance 'pe_c0_r0' (Module gru_peNESW_mac_U5)
  wire  pe_c0_r0__CGRA_Clock;
  wire  pe_c0_r0__CGRA_Enable;
  wire  pe_c0_r0__CGRA_Reset;
  wire  pe_c0_r0__ConfigIn;
  wire  pe_c0_r0__ConfigOut;
  wire  pe_c0_r0__Config_Clock;
  wire  pe_c0_r0__Config_Reset;
  wire [1:0] pe_c0_r0__Context;
  wire [31:0] pe_c0_r0__inE;
  wire [31:0] pe_c0_r0__inN;
  wire [31:0] pe_c0_r0__inS;
  wire [31:0] pe_c0_r0__inW;
  wire [31:0] pe_c0_r0__outE;
  wire [31:0] pe_c0_r0__outN;
  wire [31:0] pe_c0_r0__outS;
  wire [31:0] pe_c0_r0__outW;
  gru_peNESW_mac_U5 pe_c0_r0(
    .CGRA_Clock(pe_c0_r0__CGRA_Clock),
    .CGRA_Enable(pe_c0_r0__CGRA_Enable),
    .CGRA_Reset(pe_c0_r0__CGRA_Reset),
    .ConfigIn(pe_c0_r0__ConfigIn),
    .ConfigOut(pe_c0_r0__ConfigOut),
    .Config_Clock(pe_c0_r0__Config_Clock),
    .Config_Reset(pe_c0_r0__Config_Reset),
    .Context(pe_c0_r0__Context),
    .inE(pe_c0_r0__inE),
    .inN(pe_c0_r0__inN),
    .inS(pe_c0_r0__inS),
    .inW(pe_c0_r0__inW),
    .outE(pe_c0_r0__outE),
    .outN(pe_c0_r0__outN),
    .outS(pe_c0_r0__outS),
    .outW(pe_c0_r0__outW)
  );

  //Wire declarations for instance 'pe_c0_r1' (Module gru_peNESW_mac_U5)
  wire  pe_c0_r1__CGRA_Clock;
  wire  pe_c0_r1__CGRA_Enable;
  wire  pe_c0_r1__CGRA_Reset;
  wire  pe_c0_r1__ConfigIn;
  wire  pe_c0_r1__ConfigOut;
  wire  pe_c0_r1__Config_Clock;
  wire  pe_c0_r1__Config_Reset;
  wire [1:0] pe_c0_r1__Context;
  wire [31:0] pe_c0_r1__inE;
  wire [31:0] pe_c0_r1__inN;
  wire [31:0] pe_c0_r1__inS;
  wire [31:0] pe_c0_r1__inW;
  wire [31:0] pe_c0_r1__outE;
  wire [31:0] pe_c0_r1__outN;
  wire [31:0] pe_c0_r1__outS;
  wire [31:0] pe_c0_r1__outW;
  gru_peNESW_mac_U5 pe_c0_r1(
    .CGRA_Clock(pe_c0_r1__CGRA_Clock),
    .CGRA_Enable(pe_c0_r1__CGRA_Enable),
    .CGRA_Reset(pe_c0_r1__CGRA_Reset),
    .ConfigIn(pe_c0_r1__ConfigIn),
    .ConfigOut(pe_c0_r1__ConfigOut),
    .Config_Clock(pe_c0_r1__Config_Clock),
    .Config_Reset(pe_c0_r1__Config_Reset),
    .Context(pe_c0_r1__Context),
    .inE(pe_c0_r1__inE),
    .inN(pe_c0_r1__inN),
    .inS(pe_c0_r1__inS),
    .inW(pe_c0_r1__inW),
    .outE(pe_c0_r1__outE),
    .outN(pe_c0_r1__outN),
    .outS(pe_c0_r1__outS),
    .outW(pe_c0_r1__outW)
  );

  //Wire declarations for instance 'pe_c0_r2' (Module gru_peNESW_mac_U5)
  wire  pe_c0_r2__CGRA_Clock;
  wire  pe_c0_r2__CGRA_Enable;
  wire  pe_c0_r2__CGRA_Reset;
  wire  pe_c0_r2__ConfigIn;
  wire  pe_c0_r2__ConfigOut;
  wire  pe_c0_r2__Config_Clock;
  wire  pe_c0_r2__Config_Reset;
  wire [1:0] pe_c0_r2__Context;
  wire [31:0] pe_c0_r2__inE;
  wire [31:0] pe_c0_r2__inN;
  wire [31:0] pe_c0_r2__inS;
  wire [31:0] pe_c0_r2__inW;
  wire [31:0] pe_c0_r2__outE;
  wire [31:0] pe_c0_r2__outN;
  wire [31:0] pe_c0_r2__outS;
  wire [31:0] pe_c0_r2__outW;
  gru_peNESW_mac_U5 pe_c0_r2(
    .CGRA_Clock(pe_c0_r2__CGRA_Clock),
    .CGRA_Enable(pe_c0_r2__CGRA_Enable),
    .CGRA_Reset(pe_c0_r2__CGRA_Reset),
    .ConfigIn(pe_c0_r2__ConfigIn),
    .ConfigOut(pe_c0_r2__ConfigOut),
    .Config_Clock(pe_c0_r2__Config_Clock),
    .Config_Reset(pe_c0_r2__Config_Reset),
    .Context(pe_c0_r2__Context),
    .inE(pe_c0_r2__inE),
    .inN(pe_c0_r2__inN),
    .inS(pe_c0_r2__inS),
    .inW(pe_c0_r2__inW),
    .outE(pe_c0_r2__outE),
    .outN(pe_c0_r2__outN),
    .outS(pe_c0_r2__outS),
    .outW(pe_c0_r2__outW)
  );

  //Wire declarations for instance 'pe_c0_r3' (Module gru_peNESW_mac_U5)
  wire  pe_c0_r3__CGRA_Clock;
  wire  pe_c0_r3__CGRA_Enable;
  wire  pe_c0_r3__CGRA_Reset;
  wire  pe_c0_r3__ConfigIn;
  wire  pe_c0_r3__ConfigOut;
  wire  pe_c0_r3__Config_Clock;
  wire  pe_c0_r3__Config_Reset;
  wire [1:0] pe_c0_r3__Context;
  wire [31:0] pe_c0_r3__inE;
  wire [31:0] pe_c0_r3__inN;
  wire [31:0] pe_c0_r3__inS;
  wire [31:0] pe_c0_r3__inW;
  wire [31:0] pe_c0_r3__outE;
  wire [31:0] pe_c0_r3__outN;
  wire [31:0] pe_c0_r3__outS;
  wire [31:0] pe_c0_r3__outW;
  gru_peNESW_mac_U5 pe_c0_r3(
    .CGRA_Clock(pe_c0_r3__CGRA_Clock),
    .CGRA_Enable(pe_c0_r3__CGRA_Enable),
    .CGRA_Reset(pe_c0_r3__CGRA_Reset),
    .ConfigIn(pe_c0_r3__ConfigIn),
    .ConfigOut(pe_c0_r3__ConfigOut),
    .Config_Clock(pe_c0_r3__Config_Clock),
    .Config_Reset(pe_c0_r3__Config_Reset),
    .Context(pe_c0_r3__Context),
    .inE(pe_c0_r3__inE),
    .inN(pe_c0_r3__inN),
    .inS(pe_c0_r3__inS),
    .inW(pe_c0_r3__inW),
    .outE(pe_c0_r3__outE),
    .outN(pe_c0_r3__outN),
    .outS(pe_c0_r3__outS),
    .outW(pe_c0_r3__outW)
  );

  //Wire declarations for instance 'pe_c1_r0' (Module gru_peNESW_U6)
  wire  pe_c1_r0__CGRA_Clock;
  wire  pe_c1_r0__CGRA_Enable;
  wire  pe_c1_r0__CGRA_Reset;
  wire  pe_c1_r0__ConfigIn;
  wire  pe_c1_r0__ConfigOut;
  wire  pe_c1_r0__Config_Clock;
  wire  pe_c1_r0__Config_Reset;
  wire [1:0] pe_c1_r0__Context;
  wire [31:0] pe_c1_r0__inE;
  wire [31:0] pe_c1_r0__inN;
  wire [31:0] pe_c1_r0__inS;
  wire [31:0] pe_c1_r0__inW;
  wire [31:0] pe_c1_r0__outE;
  wire [31:0] pe_c1_r0__outN;
  wire [31:0] pe_c1_r0__outS;
  wire [31:0] pe_c1_r0__outW;
  gru_peNESW_U6 pe_c1_r0(
    .CGRA_Clock(pe_c1_r0__CGRA_Clock),
    .CGRA_Enable(pe_c1_r0__CGRA_Enable),
    .CGRA_Reset(pe_c1_r0__CGRA_Reset),
    .ConfigIn(pe_c1_r0__ConfigIn),
    .ConfigOut(pe_c1_r0__ConfigOut),
    .Config_Clock(pe_c1_r0__Config_Clock),
    .Config_Reset(pe_c1_r0__Config_Reset),
    .Context(pe_c1_r0__Context),
    .inE(pe_c1_r0__inE),
    .inN(pe_c1_r0__inN),
    .inS(pe_c1_r0__inS),
    .inW(pe_c1_r0__inW),
    .outE(pe_c1_r0__outE),
    .outN(pe_c1_r0__outN),
    .outS(pe_c1_r0__outS),
    .outW(pe_c1_r0__outW)
  );

  //Wire declarations for instance 'pe_c1_r1' (Module gru_peNESW_U6)
  wire  pe_c1_r1__CGRA_Clock;
  wire  pe_c1_r1__CGRA_Enable;
  wire  pe_c1_r1__CGRA_Reset;
  wire  pe_c1_r1__ConfigIn;
  wire  pe_c1_r1__ConfigOut;
  wire  pe_c1_r1__Config_Clock;
  wire  pe_c1_r1__Config_Reset;
  wire [1:0] pe_c1_r1__Context;
  wire [31:0] pe_c1_r1__inE;
  wire [31:0] pe_c1_r1__inN;
  wire [31:0] pe_c1_r1__inS;
  wire [31:0] pe_c1_r1__inW;
  wire [31:0] pe_c1_r1__outE;
  wire [31:0] pe_c1_r1__outN;
  wire [31:0] pe_c1_r1__outS;
  wire [31:0] pe_c1_r1__outW;
  gru_peNESW_U6 pe_c1_r1(
    .CGRA_Clock(pe_c1_r1__CGRA_Clock),
    .CGRA_Enable(pe_c1_r1__CGRA_Enable),
    .CGRA_Reset(pe_c1_r1__CGRA_Reset),
    .ConfigIn(pe_c1_r1__ConfigIn),
    .ConfigOut(pe_c1_r1__ConfigOut),
    .Config_Clock(pe_c1_r1__Config_Clock),
    .Config_Reset(pe_c1_r1__Config_Reset),
    .Context(pe_c1_r1__Context),
    .inE(pe_c1_r1__inE),
    .inN(pe_c1_r1__inN),
    .inS(pe_c1_r1__inS),
    .inW(pe_c1_r1__inW),
    .outE(pe_c1_r1__outE),
    .outN(pe_c1_r1__outN),
    .outS(pe_c1_r1__outS),
    .outW(pe_c1_r1__outW)
  );

  //Wire declarations for instance 'pe_c1_r2' (Module gru_peNESW_U6)
  wire  pe_c1_r2__CGRA_Clock;
  wire  pe_c1_r2__CGRA_Enable;
  wire  pe_c1_r2__CGRA_Reset;
  wire  pe_c1_r2__ConfigIn;
  wire  pe_c1_r2__ConfigOut;
  wire  pe_c1_r2__Config_Clock;
  wire  pe_c1_r2__Config_Reset;
  wire [1:0] pe_c1_r2__Context;
  wire [31:0] pe_c1_r2__inE;
  wire [31:0] pe_c1_r2__inN;
  wire [31:0] pe_c1_r2__inS;
  wire [31:0] pe_c1_r2__inW;
  wire [31:0] pe_c1_r2__outE;
  wire [31:0] pe_c1_r2__outN;
  wire [31:0] pe_c1_r2__outS;
  wire [31:0] pe_c1_r2__outW;
  gru_peNESW_U6 pe_c1_r2(
    .CGRA_Clock(pe_c1_r2__CGRA_Clock),
    .CGRA_Enable(pe_c1_r2__CGRA_Enable),
    .CGRA_Reset(pe_c1_r2__CGRA_Reset),
    .ConfigIn(pe_c1_r2__ConfigIn),
    .ConfigOut(pe_c1_r2__ConfigOut),
    .Config_Clock(pe_c1_r2__Config_Clock),
    .Config_Reset(pe_c1_r2__Config_Reset),
    .Context(pe_c1_r2__Context),
    .inE(pe_c1_r2__inE),
    .inN(pe_c1_r2__inN),
    .inS(pe_c1_r2__inS),
    .inW(pe_c1_r2__inW),
    .outE(pe_c1_r2__outE),
    .outN(pe_c1_r2__outN),
    .outS(pe_c1_r2__outS),
    .outW(pe_c1_r2__outW)
  );

  //Wire declarations for instance 'pe_c1_r3' (Module gru_peNESW_U6)
  wire  pe_c1_r3__CGRA_Clock;
  wire  pe_c1_r3__CGRA_Enable;
  wire  pe_c1_r3__CGRA_Reset;
  wire  pe_c1_r3__ConfigIn;
  wire  pe_c1_r3__ConfigOut;
  wire  pe_c1_r3__Config_Clock;
  wire  pe_c1_r3__Config_Reset;
  wire [1:0] pe_c1_r3__Context;
  wire [31:0] pe_c1_r3__inE;
  wire [31:0] pe_c1_r3__inN;
  wire [31:0] pe_c1_r3__inS;
  wire [31:0] pe_c1_r3__inW;
  wire [31:0] pe_c1_r3__outE;
  wire [31:0] pe_c1_r3__outN;
  wire [31:0] pe_c1_r3__outS;
  wire [31:0] pe_c1_r3__outW;
  gru_peNESW_U6 pe_c1_r3(
    .CGRA_Clock(pe_c1_r3__CGRA_Clock),
    .CGRA_Enable(pe_c1_r3__CGRA_Enable),
    .CGRA_Reset(pe_c1_r3__CGRA_Reset),
    .ConfigIn(pe_c1_r3__ConfigIn),
    .ConfigOut(pe_c1_r3__ConfigOut),
    .Config_Clock(pe_c1_r3__Config_Clock),
    .Config_Reset(pe_c1_r3__Config_Reset),
    .Context(pe_c1_r3__Context),
    .inE(pe_c1_r3__inE),
    .inN(pe_c1_r3__inN),
    .inS(pe_c1_r3__inS),
    .inW(pe_c1_r3__inW),
    .outE(pe_c1_r3__outE),
    .outN(pe_c1_r3__outN),
    .outS(pe_c1_r3__outS),
    .outW(pe_c1_r3__outW)
  );

  //Wire declarations for instance 'pe_c2_r0' (Module gru_peNESW_U6)
  wire  pe_c2_r0__CGRA_Clock;
  wire  pe_c2_r0__CGRA_Enable;
  wire  pe_c2_r0__CGRA_Reset;
  wire  pe_c2_r0__ConfigIn;
  wire  pe_c2_r0__ConfigOut;
  wire  pe_c2_r0__Config_Clock;
  wire  pe_c2_r0__Config_Reset;
  wire [1:0] pe_c2_r0__Context;
  wire [31:0] pe_c2_r0__inE;
  wire [31:0] pe_c2_r0__inN;
  wire [31:0] pe_c2_r0__inS;
  wire [31:0] pe_c2_r0__inW;
  wire [31:0] pe_c2_r0__outE;
  wire [31:0] pe_c2_r0__outN;
  wire [31:0] pe_c2_r0__outS;
  wire [31:0] pe_c2_r0__outW;
  gru_peNESW_U6 pe_c2_r0(
    .CGRA_Clock(pe_c2_r0__CGRA_Clock),
    .CGRA_Enable(pe_c2_r0__CGRA_Enable),
    .CGRA_Reset(pe_c2_r0__CGRA_Reset),
    .ConfigIn(pe_c2_r0__ConfigIn),
    .ConfigOut(pe_c2_r0__ConfigOut),
    .Config_Clock(pe_c2_r0__Config_Clock),
    .Config_Reset(pe_c2_r0__Config_Reset),
    .Context(pe_c2_r0__Context),
    .inE(pe_c2_r0__inE),
    .inN(pe_c2_r0__inN),
    .inS(pe_c2_r0__inS),
    .inW(pe_c2_r0__inW),
    .outE(pe_c2_r0__outE),
    .outN(pe_c2_r0__outN),
    .outS(pe_c2_r0__outS),
    .outW(pe_c2_r0__outW)
  );

  //Wire declarations for instance 'pe_c2_r1' (Module gru_peNESW_U6)
  wire  pe_c2_r1__CGRA_Clock;
  wire  pe_c2_r1__CGRA_Enable;
  wire  pe_c2_r1__CGRA_Reset;
  wire  pe_c2_r1__ConfigIn;
  wire  pe_c2_r1__ConfigOut;
  wire  pe_c2_r1__Config_Clock;
  wire  pe_c2_r1__Config_Reset;
  wire [1:0] pe_c2_r1__Context;
  wire [31:0] pe_c2_r1__inE;
  wire [31:0] pe_c2_r1__inN;
  wire [31:0] pe_c2_r1__inS;
  wire [31:0] pe_c2_r1__inW;
  wire [31:0] pe_c2_r1__outE;
  wire [31:0] pe_c2_r1__outN;
  wire [31:0] pe_c2_r1__outS;
  wire [31:0] pe_c2_r1__outW;
  gru_peNESW_U6 pe_c2_r1(
    .CGRA_Clock(pe_c2_r1__CGRA_Clock),
    .CGRA_Enable(pe_c2_r1__CGRA_Enable),
    .CGRA_Reset(pe_c2_r1__CGRA_Reset),
    .ConfigIn(pe_c2_r1__ConfigIn),
    .ConfigOut(pe_c2_r1__ConfigOut),
    .Config_Clock(pe_c2_r1__Config_Clock),
    .Config_Reset(pe_c2_r1__Config_Reset),
    .Context(pe_c2_r1__Context),
    .inE(pe_c2_r1__inE),
    .inN(pe_c2_r1__inN),
    .inS(pe_c2_r1__inS),
    .inW(pe_c2_r1__inW),
    .outE(pe_c2_r1__outE),
    .outN(pe_c2_r1__outN),
    .outS(pe_c2_r1__outS),
    .outW(pe_c2_r1__outW)
  );

  //Wire declarations for instance 'pe_c2_r2' (Module gru_peNESW_U6)
  wire  pe_c2_r2__CGRA_Clock;
  wire  pe_c2_r2__CGRA_Enable;
  wire  pe_c2_r2__CGRA_Reset;
  wire  pe_c2_r2__ConfigIn;
  wire  pe_c2_r2__ConfigOut;
  wire  pe_c2_r2__Config_Clock;
  wire  pe_c2_r2__Config_Reset;
  wire [1:0] pe_c2_r2__Context;
  wire [31:0] pe_c2_r2__inE;
  wire [31:0] pe_c2_r2__inN;
  wire [31:0] pe_c2_r2__inS;
  wire [31:0] pe_c2_r2__inW;
  wire [31:0] pe_c2_r2__outE;
  wire [31:0] pe_c2_r2__outN;
  wire [31:0] pe_c2_r2__outS;
  wire [31:0] pe_c2_r2__outW;
  gru_peNESW_U6 pe_c2_r2(
    .CGRA_Clock(pe_c2_r2__CGRA_Clock),
    .CGRA_Enable(pe_c2_r2__CGRA_Enable),
    .CGRA_Reset(pe_c2_r2__CGRA_Reset),
    .ConfigIn(pe_c2_r2__ConfigIn),
    .ConfigOut(pe_c2_r2__ConfigOut),
    .Config_Clock(pe_c2_r2__Config_Clock),
    .Config_Reset(pe_c2_r2__Config_Reset),
    .Context(pe_c2_r2__Context),
    .inE(pe_c2_r2__inE),
    .inN(pe_c2_r2__inN),
    .inS(pe_c2_r2__inS),
    .inW(pe_c2_r2__inW),
    .outE(pe_c2_r2__outE),
    .outN(pe_c2_r2__outN),
    .outS(pe_c2_r2__outS),
    .outW(pe_c2_r2__outW)
  );

  //Wire declarations for instance 'pe_c2_r3' (Module gru_peNESW_U6)
  wire  pe_c2_r3__CGRA_Clock;
  wire  pe_c2_r3__CGRA_Enable;
  wire  pe_c2_r3__CGRA_Reset;
  wire  pe_c2_r3__ConfigIn;
  wire  pe_c2_r3__ConfigOut;
  wire  pe_c2_r3__Config_Clock;
  wire  pe_c2_r3__Config_Reset;
  wire [1:0] pe_c2_r3__Context;
  wire [31:0] pe_c2_r3__inE;
  wire [31:0] pe_c2_r3__inN;
  wire [31:0] pe_c2_r3__inS;
  wire [31:0] pe_c2_r3__inW;
  wire [31:0] pe_c2_r3__outE;
  wire [31:0] pe_c2_r3__outN;
  wire [31:0] pe_c2_r3__outS;
  wire [31:0] pe_c2_r3__outW;
  gru_peNESW_U6 pe_c2_r3(
    .CGRA_Clock(pe_c2_r3__CGRA_Clock),
    .CGRA_Enable(pe_c2_r3__CGRA_Enable),
    .CGRA_Reset(pe_c2_r3__CGRA_Reset),
    .ConfigIn(pe_c2_r3__ConfigIn),
    .ConfigOut(pe_c2_r3__ConfigOut),
    .Config_Clock(pe_c2_r3__Config_Clock),
    .Config_Reset(pe_c2_r3__Config_Reset),
    .Context(pe_c2_r3__Context),
    .inE(pe_c2_r3__inE),
    .inN(pe_c2_r3__inN),
    .inS(pe_c2_r3__inS),
    .inW(pe_c2_r3__inW),
    .outE(pe_c2_r3__outE),
    .outN(pe_c2_r3__outN),
    .outS(pe_c2_r3__outS),
    .outW(pe_c2_r3__outW)
  );

  //Wire declarations for instance 'pe_c3_r0' (Module gru_peNESW_act_U7)
  wire  pe_c3_r0__CGRA_Clock;
  wire  pe_c3_r0__CGRA_Enable;
  wire  pe_c3_r0__CGRA_Reset;
  wire  pe_c3_r0__ConfigIn;
  wire  pe_c3_r0__ConfigOut;
  wire  pe_c3_r0__Config_Clock;
  wire  pe_c3_r0__Config_Reset;
  wire [1:0] pe_c3_r0__Context;
  wire [31:0] pe_c3_r0__inE;
  wire [31:0] pe_c3_r0__inN;
  wire [31:0] pe_c3_r0__inS;
  wire [31:0] pe_c3_r0__inW;
  wire [31:0] pe_c3_r0__outE;
  wire [31:0] pe_c3_r0__outN;
  wire [31:0] pe_c3_r0__outS;
  wire [31:0] pe_c3_r0__outW;
  gru_peNESW_act_U7 pe_c3_r0(
    .CGRA_Clock(pe_c3_r0__CGRA_Clock),
    .CGRA_Enable(pe_c3_r0__CGRA_Enable),
    .CGRA_Reset(pe_c3_r0__CGRA_Reset),
    .ConfigIn(pe_c3_r0__ConfigIn),
    .ConfigOut(pe_c3_r0__ConfigOut),
    .Config_Clock(pe_c3_r0__Config_Clock),
    .Config_Reset(pe_c3_r0__Config_Reset),
    .Context(pe_c3_r0__Context),
    .inE(pe_c3_r0__inE),
    .inN(pe_c3_r0__inN),
    .inS(pe_c3_r0__inS),
    .inW(pe_c3_r0__inW),
    .outE(pe_c3_r0__outE),
    .outN(pe_c3_r0__outN),
    .outS(pe_c3_r0__outS),
    .outW(pe_c3_r0__outW)
  );

  //Wire declarations for instance 'pe_c3_r1' (Module gru_peNESW_act_U7)
  wire  pe_c3_r1__CGRA_Clock;
  wire  pe_c3_r1__CGRA_Enable;
  wire  pe_c3_r1__CGRA_Reset;
  wire  pe_c3_r1__ConfigIn;
  wire  pe_c3_r1__ConfigOut;
  wire  pe_c3_r1__Config_Clock;
  wire  pe_c3_r1__Config_Reset;
  wire [1:0] pe_c3_r1__Context;
  wire [31:0] pe_c3_r1__inE;
  wire [31:0] pe_c3_r1__inN;
  wire [31:0] pe_c3_r1__inS;
  wire [31:0] pe_c3_r1__inW;
  wire [31:0] pe_c3_r1__outE;
  wire [31:0] pe_c3_r1__outN;
  wire [31:0] pe_c3_r1__outS;
  wire [31:0] pe_c3_r1__outW;
  gru_peNESW_act_U7 pe_c3_r1(
    .CGRA_Clock(pe_c3_r1__CGRA_Clock),
    .CGRA_Enable(pe_c3_r1__CGRA_Enable),
    .CGRA_Reset(pe_c3_r1__CGRA_Reset),
    .ConfigIn(pe_c3_r1__ConfigIn),
    .ConfigOut(pe_c3_r1__ConfigOut),
    .Config_Clock(pe_c3_r1__Config_Clock),
    .Config_Reset(pe_c3_r1__Config_Reset),
    .Context(pe_c3_r1__Context),
    .inE(pe_c3_r1__inE),
    .inN(pe_c3_r1__inN),
    .inS(pe_c3_r1__inS),
    .inW(pe_c3_r1__inW),
    .outE(pe_c3_r1__outE),
    .outN(pe_c3_r1__outN),
    .outS(pe_c3_r1__outS),
    .outW(pe_c3_r1__outW)
  );

  //Wire declarations for instance 'pe_c3_r2' (Module gru_peNESW_act_U7)
  wire  pe_c3_r2__CGRA_Clock;
  wire  pe_c3_r2__CGRA_Enable;
  wire  pe_c3_r2__CGRA_Reset;
  wire  pe_c3_r2__ConfigIn;
  wire  pe_c3_r2__ConfigOut;
  wire  pe_c3_r2__Config_Clock;
  wire  pe_c3_r2__Config_Reset;
  wire [1:0] pe_c3_r2__Context;
  wire [31:0] pe_c3_r2__inE;
  wire [31:0] pe_c3_r2__inN;
  wire [31:0] pe_c3_r2__inS;
  wire [31:0] pe_c3_r2__inW;
  wire [31:0] pe_c3_r2__outE;
  wire [31:0] pe_c3_r2__outN;
  wire [31:0] pe_c3_r2__outS;
  wire [31:0] pe_c3_r2__outW;
  gru_peNESW_act_U7 pe_c3_r2(
    .CGRA_Clock(pe_c3_r2__CGRA_Clock),
    .CGRA_Enable(pe_c3_r2__CGRA_Enable),
    .CGRA_Reset(pe_c3_r2__CGRA_Reset),
    .ConfigIn(pe_c3_r2__ConfigIn),
    .ConfigOut(pe_c3_r2__ConfigOut),
    .Config_Clock(pe_c3_r2__Config_Clock),
    .Config_Reset(pe_c3_r2__Config_Reset),
    .Context(pe_c3_r2__Context),
    .inE(pe_c3_r2__inE),
    .inN(pe_c3_r2__inN),
    .inS(pe_c3_r2__inS),
    .inW(pe_c3_r2__inW),
    .outE(pe_c3_r2__outE),
    .outN(pe_c3_r2__outN),
    .outS(pe_c3_r2__outS),
    .outW(pe_c3_r2__outW)
  );

  //Wire declarations for instance 'pe_c3_r3' (Module gru_peNESW_act_U7)
  wire  pe_c3_r3__CGRA_Clock;
  wire  pe_c3_r3__CGRA_Enable;
  wire  pe_c3_r3__CGRA_Reset;
  wire  pe_c3_r3__ConfigIn;
  wire  pe_c3_r3__ConfigOut;
  wire  pe_c3_r3__Config_Clock;
  wire  pe_c3_r3__Config_Reset;
  wire [1:0] pe_c3_r3__Context;
  wire [31:0] pe_c3_r3__inE;
  wire [31:0] pe_c3_r3__inN;
  wire [31:0] pe_c3_r3__inS;
  wire [31:0] pe_c3_r3__inW;
  wire [31:0] pe_c3_r3__outE;
  wire [31:0] pe_c3_r3__outN;
  wire [31:0] pe_c3_r3__outS;
  wire [31:0] pe_c3_r3__outW;
  gru_peNESW_act_U7 pe_c3_r3(
    .CGRA_Clock(pe_c3_r3__CGRA_Clock),
    .CGRA_Enable(pe_c3_r3__CGRA_Enable),
    .CGRA_Reset(pe_c3_r3__CGRA_Reset),
    .ConfigIn(pe_c3_r3__ConfigIn),
    .ConfigOut(pe_c3_r3__ConfigOut),
    .Config_Clock(pe_c3_r3__Config_Clock),
    .Config_Reset(pe_c3_r3__Config_Reset),
    .Context(pe_c3_r3__Context),
    .inE(pe_c3_r3__inE),
    .inN(pe_c3_r3__inN),
    .inS(pe_c3_r3__inS),
    .inW(pe_c3_r3__inW),
    .outE(pe_c3_r3__outE),
    .outN(pe_c3_r3__outN),
    .outS(pe_c3_r3__outS),
    .outW(pe_c3_r3__outW)
  );

  //All the connections
  assign context_cell__Config_Clock = Config_Clock;
  assign io_bottom_0__Config_Clock = Config_Clock;
  assign io_bottom_1__Config_Clock = Config_Clock;
  assign io_bottom_2__Config_Clock = Config_Clock;
  assign io_bottom_3__Config_Clock = Config_Clock;
  assign io_top_0__Config_Clock = Config_Clock;
  assign io_top_1__Config_Clock = Config_Clock;
  assign io_top_2__Config_Clock = Config_Clock;
  assign io_top_3__Config_Clock = Config_Clock;
  assign mem_0__Config_Clock = Config_Clock;
  assign mem_1__Config_Clock = Config_Clock;
  assign mem_2__Config_Clock = Config_Clock;
  assign mem_3__Config_Clock = Config_Clock;
  assign mem_right_0__Config_Clock = Config_Clock;
  assign mem_right_1__Config_Clock = Config_Clock;
  assign mem_right_2__Config_Clock = Config_Clock;
  assign mem_right_3__Config_Clock = Config_Clock;
  assign pe_c0_r0__Config_Clock = Config_Clock;
  assign pe_c0_r1__Config_Clock = Config_Clock;
  assign pe_c0_r2__Config_Clock = Config_Clock;
  assign pe_c0_r3__Config_Clock = Config_Clock;
  assign pe_c1_r0__Config_Clock = Config_Clock;
  assign pe_c1_r1__Config_Clock = Config_Clock;
  assign pe_c1_r2__Config_Clock = Config_Clock;
  assign pe_c1_r3__Config_Clock = Config_Clock;
  assign pe_c2_r0__Config_Clock = Config_Clock;
  assign pe_c2_r1__Config_Clock = Config_Clock;
  assign pe_c2_r2__Config_Clock = Config_Clock;
  assign pe_c2_r3__Config_Clock = Config_Clock;
  assign pe_c3_r0__Config_Clock = Config_Clock;
  assign pe_c3_r1__Config_Clock = Config_Clock;
  assign pe_c3_r2__Config_Clock = Config_Clock;
  assign pe_c3_r3__Config_Clock = Config_Clock;
  assign context_cell__Config_Reset = Config_Reset;
  assign io_bottom_0__Config_Reset = Config_Reset;
  assign io_bottom_1__Config_Reset = Config_Reset;
  assign io_bottom_2__Config_Reset = Config_Reset;
  assign io_bottom_3__Config_Reset = Config_Reset;
  assign io_top_0__Config_Reset = Config_Reset;
  assign io_top_1__Config_Reset = Config_Reset;
  assign io_top_2__Config_Reset = Config_Reset;
  assign io_top_3__Config_Reset = Config_Reset;
  assign mem_0__Config_Reset = Config_Reset;
  assign mem_1__Config_Reset = Config_Reset;
  assign mem_2__Config_Reset = Config_Reset;
  assign mem_3__Config_Reset = Config_Reset;
  assign mem_right_0__Config_Reset = Config_Reset;
  assign mem_right_1__Config_Reset = Config_Reset;
  assign mem_right_2__Config_Reset = Config_Reset;
  assign mem_right_3__Config_Reset = Config_Reset;
  assign pe_c0_r0__Config_Reset = Config_Reset;
  assign pe_c0_r1__Config_Reset = Config_Reset;
  assign pe_c0_r2__Config_Reset = Config_Reset;
  assign pe_c0_r3__Config_Reset = Config_Reset;
  assign pe_c1_r0__Config_Reset = Config_Reset;
  assign pe_c1_r1__Config_Reset = Config_Reset;
  assign pe_c1_r2__Config_Reset = Config_Reset;
  assign pe_c1_r3__Config_Reset = Config_Reset;
  assign pe_c2_r0__Config_Reset = Config_Reset;
  assign pe_c2_r1__Config_Reset = Config_Reset;
  assign pe_c2_r2__Config_Reset = Config_Reset;
  assign pe_c2_r3__Config_Reset = Config_Reset;
  assign pe_c3_r0__Config_Reset = Config_Reset;
  assign pe_c3_r1__Config_Reset = Config_Reset;
  assign pe_c3_r2__Config_Reset = Config_Reset;
  assign pe_c3_r3__Config_Reset = Config_Reset;
  assign context_cell__CGRA_Clock = CGRA_Clock;
  assign context_counter_io_bottom_0__CGRA_Clock = CGRA_Clock;
  assign context_counter_io_bottom_1__CGRA_Clock = CGRA_Clock;
  assign context_counter_io_bottom_2__CGRA_Clock = CGRA_Clock;
  assign context_counter_io_bottom_3__CGRA_Clock = CGRA_Clock;
  assign context_counter_io_top_0__CGRA_Clock = CGRA_Clock;
  assign context_counter_io_top_1__CGRA_Clock = CGRA_Clock;
  assign context_counter_io_top_2__CGRA_Clock = CGRA_Clock;
  assign context_counter_io_top_3__CGRA_Clock = CGRA_Clock;
  assign context_counter_mem_0__CGRA_Clock = CGRA_Clock;
  assign context_counter_mem_1__CGRA_Clock = CGRA_Clock;
  assign context_counter_mem_2__CGRA_Clock = CGRA_Clock;
  assign context_counter_mem_3__CGRA_Clock = CGRA_Clock;
  assign context_counter_mem_right_0__CGRA_Clock = CGRA_Clock;
  assign context_counter_mem_right_1__CGRA_Clock = CGRA_Clock;
  assign context_counter_mem_right_2__CGRA_Clock = CGRA_Clock;
  assign context_counter_mem_right_3__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c0_r0__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c0_r1__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c0_r2__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c0_r3__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c1_r0__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c1_r1__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c1_r2__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c1_r3__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c2_r0__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c2_r1__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c2_r2__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c2_r3__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c3_r0__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c3_r1__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c3_r2__CGRA_Clock = CGRA_Clock;
  assign context_counter_pe_c3_r3__CGRA_Clock = CGRA_Clock;
  assign io_bottom_0__CGRA_Clock = CGRA_Clock;
  assign io_bottom_1__CGRA_Clock = CGRA_Clock;
  assign io_bottom_2__CGRA_Clock = CGRA_Clock;
  assign io_bottom_3__CGRA_Clock = CGRA_Clock;
  assign io_top_0__CGRA_Clock = CGRA_Clock;
  assign io_top_1__CGRA_Clock = CGRA_Clock;
  assign io_top_2__CGRA_Clock = CGRA_Clock;
  assign io_top_3__CGRA_Clock = CGRA_Clock;
  assign mem_0__CGRA_Clock = CGRA_Clock;
  assign mem_1__CGRA_Clock = CGRA_Clock;
  assign mem_2__CGRA_Clock = CGRA_Clock;
  assign mem_3__CGRA_Clock = CGRA_Clock;
  assign mem_right_0__CGRA_Clock = CGRA_Clock;
  assign mem_right_1__CGRA_Clock = CGRA_Clock;
  assign mem_right_2__CGRA_Clock = CGRA_Clock;
  assign mem_right_3__CGRA_Clock = CGRA_Clock;
  assign pe_c0_r0__CGRA_Clock = CGRA_Clock;
  assign pe_c0_r1__CGRA_Clock = CGRA_Clock;
  assign pe_c0_r2__CGRA_Clock = CGRA_Clock;
  assign pe_c0_r3__CGRA_Clock = CGRA_Clock;
  assign pe_c1_r0__CGRA_Clock = CGRA_Clock;
  assign pe_c1_r1__CGRA_Clock = CGRA_Clock;
  assign pe_c1_r2__CGRA_Clock = CGRA_Clock;
  assign pe_c1_r3__CGRA_Clock = CGRA_Clock;
  assign pe_c2_r0__CGRA_Clock = CGRA_Clock;
  assign pe_c2_r1__CGRA_Clock = CGRA_Clock;
  assign pe_c2_r2__CGRA_Clock = CGRA_Clock;
  assign pe_c2_r3__CGRA_Clock = CGRA_Clock;
  assign pe_c3_r0__CGRA_Clock = CGRA_Clock;
  assign pe_c3_r1__CGRA_Clock = CGRA_Clock;
  assign pe_c3_r2__CGRA_Clock = CGRA_Clock;
  assign pe_c3_r3__CGRA_Clock = CGRA_Clock;
  assign context_cell__CGRA_Reset = CGRA_Reset;
  assign context_counter_io_bottom_0__CGRA_Reset = CGRA_Reset;
  assign context_counter_io_bottom_1__CGRA_Reset = CGRA_Reset;
  assign context_counter_io_bottom_2__CGRA_Reset = CGRA_Reset;
  assign context_counter_io_bottom_3__CGRA_Reset = CGRA_Reset;
  assign context_counter_io_top_0__CGRA_Reset = CGRA_Reset;
  assign context_counter_io_top_1__CGRA_Reset = CGRA_Reset;
  assign context_counter_io_top_2__CGRA_Reset = CGRA_Reset;
  assign context_counter_io_top_3__CGRA_Reset = CGRA_Reset;
  assign context_counter_mem_0__CGRA_Reset = CGRA_Reset;
  assign context_counter_mem_1__CGRA_Reset = CGRA_Reset;
  assign context_counter_mem_2__CGRA_Reset = CGRA_Reset;
  assign context_counter_mem_3__CGRA_Reset = CGRA_Reset;
  assign context_counter_mem_right_0__CGRA_Reset = CGRA_Reset;
  assign context_counter_mem_right_1__CGRA_Reset = CGRA_Reset;
  assign context_counter_mem_right_2__CGRA_Reset = CGRA_Reset;
  assign context_counter_mem_right_3__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c0_r0__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c0_r1__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c0_r2__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c0_r3__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c1_r0__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c1_r1__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c1_r2__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c1_r3__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c2_r0__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c2_r1__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c2_r2__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c2_r3__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c3_r0__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c3_r1__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c3_r2__CGRA_Reset = CGRA_Reset;
  assign context_counter_pe_c3_r3__CGRA_Reset = CGRA_Reset;
  assign io_bottom_0__CGRA_Reset = CGRA_Reset;
  assign io_bottom_1__CGRA_Reset = CGRA_Reset;
  assign io_bottom_2__CGRA_Reset = CGRA_Reset;
  assign io_bottom_3__CGRA_Reset = CGRA_Reset;
  assign io_top_0__CGRA_Reset = CGRA_Reset;
  assign io_top_1__CGRA_Reset = CGRA_Reset;
  assign io_top_2__CGRA_Reset = CGRA_Reset;
  assign io_top_3__CGRA_Reset = CGRA_Reset;
  assign mem_0__CGRA_Reset = CGRA_Reset;
  assign mem_1__CGRA_Reset = CGRA_Reset;
  assign mem_2__CGRA_Reset = CGRA_Reset;
  assign mem_3__CGRA_Reset = CGRA_Reset;
  assign mem_right_0__CGRA_Reset = CGRA_Reset;
  assign mem_right_1__CGRA_Reset = CGRA_Reset;
  assign mem_right_2__CGRA_Reset = CGRA_Reset;
  assign mem_right_3__CGRA_Reset = CGRA_Reset;
  assign pe_c0_r0__CGRA_Reset = CGRA_Reset;
  assign pe_c0_r1__CGRA_Reset = CGRA_Reset;
  assign pe_c0_r2__CGRA_Reset = CGRA_Reset;
  assign pe_c0_r3__CGRA_Reset = CGRA_Reset;
  assign pe_c1_r0__CGRA_Reset = CGRA_Reset;
  assign pe_c1_r1__CGRA_Reset = CGRA_Reset;
  assign pe_c1_r2__CGRA_Reset = CGRA_Reset;
  assign pe_c1_r3__CGRA_Reset = CGRA_Reset;
  assign pe_c2_r0__CGRA_Reset = CGRA_Reset;
  assign pe_c2_r1__CGRA_Reset = CGRA_Reset;
  assign pe_c2_r2__CGRA_Reset = CGRA_Reset;
  assign pe_c2_r3__CGRA_Reset = CGRA_Reset;
  assign pe_c3_r0__CGRA_Reset = CGRA_Reset;
  assign pe_c3_r1__CGRA_Reset = CGRA_Reset;
  assign pe_c3_r2__CGRA_Reset = CGRA_Reset;
  assign pe_c3_r3__CGRA_Reset = CGRA_Reset;
  assign context_cell__CGRA_Enable = CGRA_Enable;
  assign context_counter_io_bottom_0__CGRA_Enable = CGRA_Enable;
  assign context_counter_io_bottom_1__CGRA_Enable = CGRA_Enable;
  assign context_counter_io_bottom_2__CGRA_Enable = CGRA_Enable;
  assign context_counter_io_bottom_3__CGRA_Enable = CGRA_Enable;
  assign context_counter_io_top_0__CGRA_Enable = CGRA_Enable;
  assign context_counter_io_top_1__CGRA_Enable = CGRA_Enable;
  assign context_counter_io_top_2__CGRA_Enable = CGRA_Enable;
  assign context_counter_io_top_3__CGRA_Enable = CGRA_Enable;
  assign context_counter_mem_0__CGRA_Enable = CGRA_Enable;
  assign context_counter_mem_1__CGRA_Enable = CGRA_Enable;
  assign context_counter_mem_2__CGRA_Enable = CGRA_Enable;
  assign context_counter_mem_3__CGRA_Enable = CGRA_Enable;
  assign context_counter_mem_right_0__CGRA_Enable = CGRA_Enable;
  assign context_counter_mem_right_1__CGRA_Enable = CGRA_Enable;
  assign context_counter_mem_right_2__CGRA_Enable = CGRA_Enable;
  assign context_counter_mem_right_3__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c0_r0__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c0_r1__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c0_r2__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c0_r3__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c1_r0__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c1_r1__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c1_r2__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c1_r3__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c2_r0__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c2_r1__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c2_r2__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c2_r3__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c3_r0__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c3_r1__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c3_r2__CGRA_Enable = CGRA_Enable;
  assign context_counter_pe_c3_r3__CGRA_Enable = CGRA_Enable;
  assign io_bottom_0__CGRA_Enable = CGRA_Enable;
  assign io_bottom_1__CGRA_Enable = CGRA_Enable;
  assign io_bottom_2__CGRA_Enable = CGRA_Enable;
  assign io_bottom_3__CGRA_Enable = CGRA_Enable;
  assign io_top_0__CGRA_Enable = CGRA_Enable;
  assign io_top_1__CGRA_Enable = CGRA_Enable;
  assign io_top_2__CGRA_Enable = CGRA_Enable;
  assign io_top_3__CGRA_Enable = CGRA_Enable;
  assign mem_0__CGRA_Enable = CGRA_Enable;
  assign mem_1__CGRA_Enable = CGRA_Enable;
  assign mem_2__CGRA_Enable = CGRA_Enable;
  assign mem_3__CGRA_Enable = CGRA_Enable;
  assign mem_right_0__CGRA_Enable = CGRA_Enable;
  assign mem_right_1__CGRA_Enable = CGRA_Enable;
  assign mem_right_2__CGRA_Enable = CGRA_Enable;
  assign mem_right_3__CGRA_Enable = CGRA_Enable;
  assign pe_c0_r0__CGRA_Enable = CGRA_Enable;
  assign pe_c0_r1__CGRA_Enable = CGRA_Enable;
  assign pe_c0_r2__CGRA_Enable = CGRA_Enable;
  assign pe_c0_r3__CGRA_Enable = CGRA_Enable;
  assign pe_c1_r0__CGRA_Enable = CGRA_Enable;
  assign pe_c1_r1__CGRA_Enable = CGRA_Enable;
  assign pe_c1_r2__CGRA_Enable = CGRA_Enable;
  assign pe_c1_r3__CGRA_Enable = CGRA_Enable;
  assign pe_c2_r0__CGRA_Enable = CGRA_Enable;
  assign pe_c2_r1__CGRA_Enable = CGRA_Enable;
  assign pe_c2_r2__CGRA_Enable = CGRA_Enable;
  assign pe_c2_r3__CGRA_Enable = CGRA_Enable;
  assign pe_c3_r0__CGRA_Enable = CGRA_Enable;
  assign pe_c3_r1__CGRA_Enable = CGRA_Enable;
  assign pe_c3_r2__CGRA_Enable = CGRA_Enable;
  assign pe_c3_r3__CGRA_Enable = CGRA_Enable;
  assign mem_0__in0[31:0] = pe_c0_r0__outW[31:0];
  assign mem_1__in0[31:0] = pe_c0_r0__outW[31:0];
  assign mem_2__in0[31:0] = pe_c0_r0__outW[31:0];
  assign mem_3__in0[31:0] = pe_c0_r0__outW[31:0];
  assign context_counter_pe_c0_r0__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c0_r1__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c0_r2__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c0_r3__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c1_r0__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c1_r1__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c1_r2__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c1_r3__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c2_r0__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c2_r1__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c2_r2__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c2_r3__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c3_r0__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c3_r1__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c3_r2__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_pe_c3_r3__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_mem_0__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_mem_right_0__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_mem_1__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_mem_right_1__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_mem_2__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_mem_right_2__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_mem_3__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_mem_right_3__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_io_top_0__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_io_bottom_0__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_io_top_1__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_io_bottom_1__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_io_top_2__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_io_bottom_2__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_io_top_3__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign context_counter_io_bottom_3__Context_Used[1:0] = context_cell__Context_Used[1:0];
  assign pe_c0_r1__inN[31:0] = pe_c0_r0__outS[31:0];
  assign io_top_0__in[31:0] = pe_c0_r0__outN[31:0];
  assign pe_c1_r0__inW[31:0] = pe_c0_r0__outE[31:0];
  assign pe_c0_r0__Context[1:0] = context_counter_pe_c0_r0__Context[1:0];
  assign pe_c0_r0__inS[31:0] = pe_c0_r1__outN[31:0];
  assign pe_c1_r1__inW[31:0] = pe_c0_r1__outE[31:0];
  assign pe_c0_r2__inN[31:0] = pe_c0_r1__outS[31:0];
  assign mem_0__in1[31:0] = pe_c0_r1__outW[31:0];
  assign mem_1__in1[31:0] = pe_c0_r1__outW[31:0];
  assign mem_2__in1[31:0] = pe_c0_r1__outW[31:0];
  assign mem_3__in1[31:0] = pe_c0_r1__outW[31:0];
  assign pe_c0_r1__Context[1:0] = context_counter_pe_c0_r1__Context[1:0];
  assign pe_c0_r1__inS[31:0] = pe_c0_r2__outN[31:0];
  assign pe_c1_r2__inW[31:0] = pe_c0_r2__outE[31:0];
  assign pe_c0_r3__inN[31:0] = pe_c0_r2__outS[31:0];
  assign mem_0__in2[31:0] = pe_c0_r2__outW[31:0];
  assign mem_1__in2[31:0] = pe_c0_r2__outW[31:0];
  assign mem_2__in2[31:0] = pe_c0_r2__outW[31:0];
  assign mem_3__in2[31:0] = pe_c0_r2__outW[31:0];
  assign pe_c0_r2__Context[1:0] = context_counter_pe_c0_r2__Context[1:0];
  assign pe_c0_r2__inS[31:0] = pe_c0_r3__outN[31:0];
  assign pe_c1_r3__inW[31:0] = pe_c0_r3__outE[31:0];
  assign io_bottom_0__in[31:0] = pe_c0_r3__outS[31:0];
  assign mem_0__in3[31:0] = pe_c0_r3__outW[31:0];
  assign mem_1__in3[31:0] = pe_c0_r3__outW[31:0];
  assign mem_2__in3[31:0] = pe_c0_r3__outW[31:0];
  assign mem_3__in3[31:0] = pe_c0_r3__outW[31:0];
  assign pe_c0_r3__Context[1:0] = context_counter_pe_c0_r3__Context[1:0];
  assign io_top_1__in[31:0] = pe_c1_r0__outN[31:0];
  assign pe_c2_r0__inW[31:0] = pe_c1_r0__outE[31:0];
  assign pe_c1_r1__inN[31:0] = pe_c1_r0__outS[31:0];
  assign pe_c0_r0__inE[31:0] = pe_c1_r0__outW[31:0];
  assign pe_c1_r0__Context[1:0] = context_counter_pe_c1_r0__Context[1:0];
  assign pe_c1_r0__inS[31:0] = pe_c1_r1__outN[31:0];
  assign pe_c2_r1__inW[31:0] = pe_c1_r1__outE[31:0];
  assign pe_c1_r2__inN[31:0] = pe_c1_r1__outS[31:0];
  assign pe_c0_r1__inE[31:0] = pe_c1_r1__outW[31:0];
  assign pe_c1_r1__Context[1:0] = context_counter_pe_c1_r1__Context[1:0];
  assign pe_c1_r1__inS[31:0] = pe_c1_r2__outN[31:0];
  assign pe_c2_r2__inW[31:0] = pe_c1_r2__outE[31:0];
  assign pe_c1_r3__inN[31:0] = pe_c1_r2__outS[31:0];
  assign pe_c0_r2__inE[31:0] = pe_c1_r2__outW[31:0];
  assign pe_c1_r2__Context[1:0] = context_counter_pe_c1_r2__Context[1:0];
  assign pe_c1_r2__inS[31:0] = pe_c1_r3__outN[31:0];
  assign pe_c2_r3__inW[31:0] = pe_c1_r3__outE[31:0];
  assign io_bottom_1__in[31:0] = pe_c1_r3__outS[31:0];
  assign pe_c0_r3__inE[31:0] = pe_c1_r3__outW[31:0];
  assign pe_c1_r3__Context[1:0] = context_counter_pe_c1_r3__Context[1:0];
  assign io_top_2__in[31:0] = pe_c2_r0__outN[31:0];
  assign pe_c3_r0__inW[31:0] = pe_c2_r0__outE[31:0];
  assign pe_c2_r1__inN[31:0] = pe_c2_r0__outS[31:0];
  assign pe_c1_r0__inE[31:0] = pe_c2_r0__outW[31:0];
  assign pe_c2_r0__Context[1:0] = context_counter_pe_c2_r0__Context[1:0];
  assign pe_c2_r0__inS[31:0] = pe_c2_r1__outN[31:0];
  assign pe_c3_r1__inW[31:0] = pe_c2_r1__outE[31:0];
  assign pe_c2_r2__inN[31:0] = pe_c2_r1__outS[31:0];
  assign pe_c1_r1__inE[31:0] = pe_c2_r1__outW[31:0];
  assign pe_c2_r1__Context[1:0] = context_counter_pe_c2_r1__Context[1:0];
  assign pe_c2_r1__inS[31:0] = pe_c2_r2__outN[31:0];
  assign pe_c3_r2__inW[31:0] = pe_c2_r2__outE[31:0];
  assign pe_c2_r3__inN[31:0] = pe_c2_r2__outS[31:0];
  assign pe_c1_r2__inE[31:0] = pe_c2_r2__outW[31:0];
  assign pe_c2_r2__Context[1:0] = context_counter_pe_c2_r2__Context[1:0];
  assign pe_c2_r2__inS[31:0] = pe_c2_r3__outN[31:0];
  assign pe_c3_r3__inW[31:0] = pe_c2_r3__outE[31:0];
  assign io_bottom_2__in[31:0] = pe_c2_r3__outS[31:0];
  assign pe_c1_r3__inE[31:0] = pe_c2_r3__outW[31:0];
  assign pe_c2_r3__Context[1:0] = context_counter_pe_c2_r3__Context[1:0];
  assign io_top_3__in[31:0] = pe_c3_r0__outN[31:0];
  assign mem_right_0__in0[31:0] = pe_c3_r0__outE[31:0];
  assign mem_right_1__in0[31:0] = pe_c3_r0__outE[31:0];
  assign mem_right_2__in0[31:0] = pe_c3_r0__outE[31:0];
  assign mem_right_3__in0[31:0] = pe_c3_r0__outE[31:0];
  assign pe_c3_r1__inN[31:0] = pe_c3_r0__outS[31:0];
  assign pe_c2_r0__inE[31:0] = pe_c3_r0__outW[31:0];
  assign pe_c3_r0__Context[1:0] = context_counter_pe_c3_r0__Context[1:0];
  assign pe_c3_r0__inS[31:0] = pe_c3_r1__outN[31:0];
  assign mem_right_0__in1[31:0] = pe_c3_r1__outE[31:0];
  assign mem_right_1__in1[31:0] = pe_c3_r1__outE[31:0];
  assign mem_right_2__in1[31:0] = pe_c3_r1__outE[31:0];
  assign mem_right_3__in1[31:0] = pe_c3_r1__outE[31:0];
  assign pe_c3_r2__inN[31:0] = pe_c3_r1__outS[31:0];
  assign pe_c2_r1__inE[31:0] = pe_c3_r1__outW[31:0];
  assign pe_c3_r1__Context[1:0] = context_counter_pe_c3_r1__Context[1:0];
  assign pe_c3_r1__inS[31:0] = pe_c3_r2__outN[31:0];
  assign mem_right_0__in2[31:0] = pe_c3_r2__outE[31:0];
  assign mem_right_1__in2[31:0] = pe_c3_r2__outE[31:0];
  assign mem_right_2__in2[31:0] = pe_c3_r2__outE[31:0];
  assign mem_right_3__in2[31:0] = pe_c3_r2__outE[31:0];
  assign pe_c3_r3__inN[31:0] = pe_c3_r2__outS[31:0];
  assign pe_c2_r2__inE[31:0] = pe_c3_r2__outW[31:0];
  assign pe_c3_r2__Context[1:0] = context_counter_pe_c3_r2__Context[1:0];
  assign pe_c3_r2__inS[31:0] = pe_c3_r3__outN[31:0];
  assign mem_right_0__in3[31:0] = pe_c3_r3__outE[31:0];
  assign mem_right_1__in3[31:0] = pe_c3_r3__outE[31:0];
  assign mem_right_2__in3[31:0] = pe_c3_r3__outE[31:0];
  assign mem_right_3__in3[31:0] = pe_c3_r3__outE[31:0];
  assign io_bottom_3__in[31:0] = pe_c3_r3__outS[31:0];
  assign pe_c2_r3__inE[31:0] = pe_c3_r3__outW[31:0];
  assign pe_c3_r3__Context[1:0] = context_counter_pe_c3_r3__Context[1:0];
  assign pe_c0_r0__inW[31:0] = mem_0__out[31:0];
  assign mem_0__Context[1:0] = context_counter_mem_0__Context[1:0];
  assign pe_c3_r0__inE[31:0] = mem_right_0__out[31:0];
  assign mem_right_0__Context[1:0] = context_counter_mem_right_0__Context[1:0];
  assign pe_c0_r1__inW[31:0] = mem_1__out[31:0];
  assign mem_1__Context[1:0] = context_counter_mem_1__Context[1:0];
  assign pe_c3_r1__inE[31:0] = mem_right_1__out[31:0];
  assign mem_right_1__Context[1:0] = context_counter_mem_right_1__Context[1:0];
  assign pe_c0_r2__inW[31:0] = mem_2__out[31:0];
  assign mem_2__Context[1:0] = context_counter_mem_2__Context[1:0];
  assign pe_c3_r2__inE[31:0] = mem_right_2__out[31:0];
  assign mem_right_2__Context[1:0] = context_counter_mem_right_2__Context[1:0];
  assign pe_c0_r3__inW[31:0] = mem_3__out[31:0];
  assign mem_3__Context[1:0] = context_counter_mem_3__Context[1:0];
  assign pe_c3_r3__inE[31:0] = mem_right_3__out[31:0];
  assign mem_right_3__Context[1:0] = context_counter_mem_right_3__Context[1:0];
  assign pe_c0_r0__inN[31:0] = io_top_0__out[31:0];
  assign io_top_0__Context[1:0] = context_counter_io_top_0__Context[1:0];
  assign pe_c0_r3__inS[31:0] = io_bottom_0__out[31:0];
  assign io_bottom_0__Context[1:0] = context_counter_io_bottom_0__Context[1:0];
  assign pe_c1_r0__inN[31:0] = io_top_1__out[31:0];
  assign io_top_1__Context[1:0] = context_counter_io_top_1__Context[1:0];
  assign pe_c1_r3__inS[31:0] = io_bottom_1__out[31:0];
  assign io_bottom_1__Context[1:0] = context_counter_io_bottom_1__Context[1:0];
  assign pe_c2_r0__inN[31:0] = io_top_2__out[31:0];
  assign io_top_2__Context[1:0] = context_counter_io_top_2__Context[1:0];
  assign pe_c2_r3__inS[31:0] = io_bottom_2__out[31:0];
  assign io_bottom_2__Context[1:0] = context_counter_io_bottom_2__Context[1:0];
  assign pe_c3_r0__inN[31:0] = io_top_3__out[31:0];
  assign io_top_3__Context[1:0] = context_counter_io_top_3__Context[1:0];
  assign pe_c3_r3__inS[31:0] = io_bottom_3__out[31:0];
  assign io_bottom_3__Context[1:0] = context_counter_io_bottom_3__Context[1:0];
  assign context_cell__ConfigIn = ConfigIn;
  assign io_bottom_0__ConfigIn = context_cell__ConfigOut;
  assign io_bottom_1__ConfigIn = io_bottom_0__ConfigOut;
  assign io_bottom_2__ConfigIn = io_bottom_1__ConfigOut;
  assign io_bottom_3__ConfigIn = io_bottom_2__ConfigOut;
  assign io_top_0__ConfigIn = io_bottom_3__ConfigOut;
  assign io_top_1__ConfigIn = io_top_0__ConfigOut;
  assign io_top_2__ConfigIn = io_top_1__ConfigOut;
  assign io_top_3__ConfigIn = io_top_2__ConfigOut;
  assign mem_0__ConfigIn = io_top_3__ConfigOut;
  assign mem_1__ConfigIn = mem_0__ConfigOut;
  assign mem_2__ConfigIn = mem_1__ConfigOut;
  assign mem_3__ConfigIn = mem_2__ConfigOut;
  assign mem_right_0__ConfigIn = mem_3__ConfigOut;
  assign mem_right_1__ConfigIn = mem_right_0__ConfigOut;
  assign mem_right_2__ConfigIn = mem_right_1__ConfigOut;
  assign mem_right_3__ConfigIn = mem_right_2__ConfigOut;
  assign pe_c0_r0__ConfigIn = mem_right_3__ConfigOut;
  assign pe_c0_r1__ConfigIn = pe_c0_r0__ConfigOut;
  assign pe_c0_r2__ConfigIn = pe_c0_r1__ConfigOut;
  assign pe_c0_r3__ConfigIn = pe_c0_r2__ConfigOut;
  assign pe_c1_r0__ConfigIn = pe_c0_r3__ConfigOut;
  assign pe_c1_r1__ConfigIn = pe_c1_r0__ConfigOut;
  assign pe_c1_r2__ConfigIn = pe_c1_r1__ConfigOut;
  assign pe_c1_r3__ConfigIn = pe_c1_r2__ConfigOut;
  assign pe_c2_r0__ConfigIn = pe_c1_r3__ConfigOut;
  assign pe_c2_r1__ConfigIn = pe_c2_r0__ConfigOut;
  assign pe_c2_r2__ConfigIn = pe_c2_r1__ConfigOut;
  assign pe_c2_r3__ConfigIn = pe_c2_r2__ConfigOut;
  assign pe_c3_r0__ConfigIn = pe_c2_r3__ConfigOut;
  assign pe_c3_r1__ConfigIn = pe_c3_r0__ConfigOut;
  assign pe_c3_r2__ConfigIn = pe_c3_r1__ConfigOut;
  assign pe_c3_r3__ConfigIn = pe_c3_r2__ConfigOut;
  assign ConfigOut = pe_c3_r3__ConfigOut;
  assign io_bottom_0__IOPin_bidir_in[31:0] = io_bottom_0_IOPin_bidir_in[31:0];
  assign io_bottom_0_IOPin_bidir_out[31:0] = io_bottom_0__IOPin_bidir_out[31:0];
  assign io_bottom_1__IOPin_bidir_in[31:0] = io_bottom_1_IOPin_bidir_in[31:0];
  assign io_bottom_1_IOPin_bidir_out[31:0] = io_bottom_1__IOPin_bidir_out[31:0];
  assign io_bottom_2__IOPin_bidir_in[31:0] = io_bottom_2_IOPin_bidir_in[31:0];
  assign io_bottom_2_IOPin_bidir_out[31:0] = io_bottom_2__IOPin_bidir_out[31:0];
  assign io_top_1__IOPin_bidir_in[31:0] = io_top_1_IOPin_bidir_in[31:0];
  assign io_bottom_3__IOPin_bidir_in[31:0] = io_bottom_3_IOPin_bidir_in[31:0];
  assign io_bottom_3_IOPin_bidir_out[31:0] = io_bottom_3__IOPin_bidir_out[31:0];
  assign io_top_0__IOPin_bidir_in[31:0] = io_top_0_IOPin_bidir_in[31:0];
  assign io_top_0_IOPin_bidir_out[31:0] = io_top_0__IOPin_bidir_out[31:0];
  assign io_top_1_IOPin_bidir_out[31:0] = io_top_1__IOPin_bidir_out[31:0];
  assign io_top_2__IOPin_bidir_in[31:0] = io_top_2_IOPin_bidir_in[31:0];
  assign io_top_2_IOPin_bidir_out[31:0] = io_top_2__IOPin_bidir_out[31:0];
  assign io_top_3__IOPin_bidir_in[31:0] = io_top_3_IOPin_bidir_in[31:0];
  assign io_top_3_IOPin_bidir_out[31:0] = io_top_3__IOPin_bidir_out[31:0];
  assign mem_0_mem_unit_addr_to_ram[31:0] = mem_0__mem_unit_addr_to_ram[31:0];
  assign mem_0_mem_unit_data_in_to_ram[31:0] = mem_0__mem_unit_data_in_to_ram[31:0];
  assign mem_1_mem_unit_addr_to_ram[31:0] = mem_1__mem_unit_addr_to_ram[31:0];
  assign mem_0__mem_unit_data_out_from_ram[31:0] = mem_0_mem_unit_data_out_from_ram[31:0];
  assign mem_0_mem_unit_w_rq_to_ram[0:0] = mem_0__mem_unit_w_rq_to_ram[0:0];
  assign mem_1__mem_unit_data_out_from_ram[31:0] = mem_1_mem_unit_data_out_from_ram[31:0];
  assign mem_1_mem_unit_data_in_to_ram[31:0] = mem_1__mem_unit_data_in_to_ram[31:0];
  assign mem_2_mem_unit_addr_to_ram[31:0] = mem_2__mem_unit_addr_to_ram[31:0];
  assign mem_1_mem_unit_w_rq_to_ram[0:0] = mem_1__mem_unit_w_rq_to_ram[0:0];
  assign mem_right_1_mem_unit_addr_to_ram[31:0] = mem_right_1__mem_unit_addr_to_ram[31:0];
  assign mem_2_mem_unit_data_in_to_ram[31:0] = mem_2__mem_unit_data_in_to_ram[31:0];
  assign mem_2__mem_unit_data_out_from_ram[31:0] = mem_2_mem_unit_data_out_from_ram[31:0];
  assign mem_2_mem_unit_w_rq_to_ram[0:0] = mem_2__mem_unit_w_rq_to_ram[0:0];
  assign mem_3_mem_unit_addr_to_ram[31:0] = mem_3__mem_unit_addr_to_ram[31:0];
  assign mem_3_mem_unit_data_in_to_ram[31:0] = mem_3__mem_unit_data_in_to_ram[31:0];
  assign mem_3__mem_unit_data_out_from_ram[31:0] = mem_3_mem_unit_data_out_from_ram[31:0];
  assign mem_3_mem_unit_w_rq_to_ram[0:0] = mem_3__mem_unit_w_rq_to_ram[0:0];
  assign mem_right_0_mem_unit_addr_to_ram[31:0] = mem_right_0__mem_unit_addr_to_ram[31:0];
  assign mem_right_0_mem_unit_data_in_to_ram[31:0] = mem_right_0__mem_unit_data_in_to_ram[31:0];
  assign mem_right_0__mem_unit_data_out_from_ram[31:0] = mem_right_0_mem_unit_data_out_from_ram[31:0];
  assign mem_right_0_mem_unit_w_rq_to_ram[0:0] = mem_right_0__mem_unit_w_rq_to_ram[0:0];
  assign mem_right_1__mem_unit_data_out_from_ram[31:0] = mem_right_1_mem_unit_data_out_from_ram[31:0];
  assign mem_right_1_mem_unit_data_in_to_ram[31:0] = mem_right_1__mem_unit_data_in_to_ram[31:0];
  assign mem_right_1_mem_unit_w_rq_to_ram[0:0] = mem_right_1__mem_unit_w_rq_to_ram[0:0];
  assign mem_right_2_mem_unit_addr_to_ram[31:0] = mem_right_2__mem_unit_addr_to_ram[31:0];
  assign mem_right_2_mem_unit_data_in_to_ram[31:0] = mem_right_2__mem_unit_data_in_to_ram[31:0];
  assign mem_right_2__mem_unit_data_out_from_ram[31:0] = mem_right_2_mem_unit_data_out_from_ram[31:0];
  assign mem_right_3_mem_unit_addr_to_ram[31:0] = mem_right_3__mem_unit_addr_to_ram[31:0];
  assign mem_right_2_mem_unit_w_rq_to_ram[0:0] = mem_right_2__mem_unit_w_rq_to_ram[0:0];
  assign mem_right_3_mem_unit_data_in_to_ram[31:0] = mem_right_3__mem_unit_data_in_to_ram[31:0];
  assign mem_right_3__mem_unit_data_out_from_ram[31:0] = mem_right_3_mem_unit_data_out_from_ram[31:0];
  assign mem_right_3_mem_unit_w_rq_to_ram[0:0] = mem_right_3__mem_unit_w_rq_to_ram[0:0];

endmodule //cgra_U0
