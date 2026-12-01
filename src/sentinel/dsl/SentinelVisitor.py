# Generated from Sentinel.g4 by ANTLR 4.9.3
from antlr4 import *
if __name__ is not None and "." in __name__:
    from .SentinelParser import SentinelParser
else:
    from SentinelParser import SentinelParser

# This class defines a complete generic visitor for a parse tree produced by SentinelParser.

class SentinelVisitor(ParseTreeVisitor):

    # Visit a parse tree produced by SentinelParser#root.
    def visitRoot(self, ctx:SentinelParser.RootContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#policy.
    def visitPolicy(self, ctx:SentinelParser.PolicyContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#condition.
    def visitCondition(self, ctx:SentinelParser.ConditionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#condition_exp.
    def visitCondition_exp(self, ctx:SentinelParser.Condition_expContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#function.
    def visitFunction(self, ctx:SentinelParser.FunctionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#func_name.
    def visitFunc_name(self, ctx:SentinelParser.Func_nameContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#parameters.
    def visitParameters(self, ctx:SentinelParser.ParametersContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#parameter.
    def visitParameter(self, ctx:SentinelParser.ParameterContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#field.
    def visitField(self, ctx:SentinelParser.FieldContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#comparator.
    def visitComparator(self, ctx:SentinelParser.ComparatorContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#action.
    def visitAction(self, ctx:SentinelParser.ActionContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#action_name.
    def visitAction_name(self, ctx:SentinelParser.Action_nameContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by SentinelParser#network_param.
    def visitNetwork_param(self, ctx:SentinelParser.Network_paramContext):
        return self.visitChildren(ctx)



del SentinelParser