# Generated from Sentinel.g4 by ANTLR 4.9.3
from antlr4 import *
if __name__ is not None and "." in __name__:
    from .SentinelParser import SentinelParser
else:
    from SentinelParser import SentinelParser

# This class defines a complete listener for a parse tree produced by SentinelParser.
class SentinelListener(ParseTreeListener):

    # Enter a parse tree produced by SentinelParser#root.
    def enterRoot(self, ctx:SentinelParser.RootContext):
        pass

    # Exit a parse tree produced by SentinelParser#root.
    def exitRoot(self, ctx:SentinelParser.RootContext):
        pass


    # Enter a parse tree produced by SentinelParser#policy.
    def enterPolicy(self, ctx:SentinelParser.PolicyContext):
        pass

    # Exit a parse tree produced by SentinelParser#policy.
    def exitPolicy(self, ctx:SentinelParser.PolicyContext):
        pass


    # Enter a parse tree produced by SentinelParser#condition.
    def enterCondition(self, ctx:SentinelParser.ConditionContext):
        pass

    # Exit a parse tree produced by SentinelParser#condition.
    def exitCondition(self, ctx:SentinelParser.ConditionContext):
        pass


    # Enter a parse tree produced by SentinelParser#condition_exp.
    def enterCondition_exp(self, ctx:SentinelParser.Condition_expContext):
        pass

    # Exit a parse tree produced by SentinelParser#condition_exp.
    def exitCondition_exp(self, ctx:SentinelParser.Condition_expContext):
        pass


    # Enter a parse tree produced by SentinelParser#function.
    def enterFunction(self, ctx:SentinelParser.FunctionContext):
        pass

    # Exit a parse tree produced by SentinelParser#function.
    def exitFunction(self, ctx:SentinelParser.FunctionContext):
        pass


    # Enter a parse tree produced by SentinelParser#func_name.
    def enterFunc_name(self, ctx:SentinelParser.Func_nameContext):
        pass

    # Exit a parse tree produced by SentinelParser#func_name.
    def exitFunc_name(self, ctx:SentinelParser.Func_nameContext):
        pass


    # Enter a parse tree produced by SentinelParser#parameters.
    def enterParameters(self, ctx:SentinelParser.ParametersContext):
        pass

    # Exit a parse tree produced by SentinelParser#parameters.
    def exitParameters(self, ctx:SentinelParser.ParametersContext):
        pass


    # Enter a parse tree produced by SentinelParser#parameter.
    def enterParameter(self, ctx:SentinelParser.ParameterContext):
        pass

    # Exit a parse tree produced by SentinelParser#parameter.
    def exitParameter(self, ctx:SentinelParser.ParameterContext):
        pass


    # Enter a parse tree produced by SentinelParser#field.
    def enterField(self, ctx:SentinelParser.FieldContext):
        pass

    # Exit a parse tree produced by SentinelParser#field.
    def exitField(self, ctx:SentinelParser.FieldContext):
        pass


    # Enter a parse tree produced by SentinelParser#comparator.
    def enterComparator(self, ctx:SentinelParser.ComparatorContext):
        pass

    # Exit a parse tree produced by SentinelParser#comparator.
    def exitComparator(self, ctx:SentinelParser.ComparatorContext):
        pass


    # Enter a parse tree produced by SentinelParser#action.
    def enterAction(self, ctx:SentinelParser.ActionContext):
        pass

    # Exit a parse tree produced by SentinelParser#action.
    def exitAction(self, ctx:SentinelParser.ActionContext):
        pass


    # Enter a parse tree produced by SentinelParser#action_name.
    def enterAction_name(self, ctx:SentinelParser.Action_nameContext):
        pass

    # Exit a parse tree produced by SentinelParser#action_name.
    def exitAction_name(self, ctx:SentinelParser.Action_nameContext):
        pass


    # Enter a parse tree produced by SentinelParser#network_param.
    def enterNetwork_param(self, ctx:SentinelParser.Network_paramContext):
        pass

    # Exit a parse tree produced by SentinelParser#network_param.
    def exitNetwork_param(self, ctx:SentinelParser.Network_paramContext):
        pass



del SentinelParser