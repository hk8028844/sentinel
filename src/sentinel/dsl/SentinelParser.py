# Generated from Sentinel.g4 by ANTLR 4.9.3
# encoding: utf-8
from antlr4 import *
from io import StringIO
import sys
if sys.version_info[1] > 5:
	from typing import TextIO
else:
	from typing.io import TextIO


def serializedATN():
    with StringIO() as buf:
        buf.write("\3\u608b\ua72a\u8133\ub9ed\u417c\u3be7\u7786\u5964\3\'")
        buf.write("o\4\2\t\2\4\3\t\3\4\4\t\4\4\5\t\5\4\6\t\6\4\7\t\7\4\b")
        buf.write("\t\b\4\t\t\t\4\n\t\n\4\13\t\13\4\f\t\f\4\r\t\r\4\16\t")
        buf.write("\16\3\2\6\2\36\n\2\r\2\16\2\37\3\2\3\2\3\3\3\3\3\3\3\3")
        buf.write("\3\3\3\3\3\3\3\3\3\3\3\4\3\4\3\4\3\4\3\4\3\4\3\4\3\4\5")
        buf.write("\4\65\n\4\3\4\3\4\3\4\3\4\3\4\3\4\7\4=\n\4\f\4\16\4@\13")
        buf.write("\4\3\5\3\5\5\5D\n\5\3\6\3\6\3\6\5\6I\n\6\3\6\3\6\3\7\3")
        buf.write("\7\3\b\3\b\3\b\7\bR\n\b\f\b\16\bU\13\b\3\t\3\t\3\t\3\t")
        buf.write("\3\t\3\t\5\t]\n\t\3\n\3\n\3\13\3\13\3\13\3\f\3\f\3\f\3")
        buf.write("\f\3\f\5\fi\n\f\3\r\3\r\3\16\3\16\3\16\2\3\6\17\2\4\6")
        buf.write("\b\n\f\16\20\22\24\26\30\32\2\6\3\2\r\24\3\2\27\31\3\2")
        buf.write("\32 \3\2!\"\2m\2\35\3\2\2\2\4#\3\2\2\2\6\64\3\2\2\2\b")
        buf.write("A\3\2\2\2\nE\3\2\2\2\fL\3\2\2\2\16N\3\2\2\2\20\\\3\2\2")
        buf.write("\2\22^\3\2\2\2\24`\3\2\2\2\26c\3\2\2\2\30j\3\2\2\2\32")
        buf.write("l\3\2\2\2\34\36\5\4\3\2\35\34\3\2\2\2\36\37\3\2\2\2\37")
        buf.write("\35\3\2\2\2\37 \3\2\2\2 !\3\2\2\2!\"\7\2\2\3\"\3\3\2\2")
        buf.write("\2#$\7\3\2\2$%\7#\2\2%&\7\4\2\2&\'\7\5\2\2\'(\5\6\4\2")
        buf.write("()\7\6\2\2)*\5\26\f\2*+\7\7\2\2+\5\3\2\2\2,-\b\4\1\2-")
        buf.write(".\7\b\2\2.\65\5\6\4\7/\60\7\13\2\2\60\61\5\6\4\2\61\62")
        buf.write("\7\f\2\2\62\65\3\2\2\2\63\65\5\b\5\2\64,\3\2\2\2\64/\3")
        buf.write("\2\2\2\64\63\3\2\2\2\65>\3\2\2\2\66\67\f\6\2\2\678\7\t")
        buf.write("\2\28=\5\6\4\79:\f\5\2\2:;\7\n\2\2;=\5\6\4\6<\66\3\2\2")
        buf.write("\2<9\3\2\2\2=@\3\2\2\2><\3\2\2\2>?\3\2\2\2?\7\3\2\2\2")
        buf.write("@>\3\2\2\2AC\5\n\6\2BD\5\24\13\2CB\3\2\2\2CD\3\2\2\2D")
        buf.write("\t\3\2\2\2EF\5\f\7\2FH\7\13\2\2GI\5\16\b\2HG\3\2\2\2H")
        buf.write("I\3\2\2\2IJ\3\2\2\2JK\7\f\2\2K\13\3\2\2\2LM\t\2\2\2M\r")
        buf.write("\3\2\2\2NS\5\20\t\2OP\7\25\2\2PR\5\20\t\2QO\3\2\2\2RU")
        buf.write("\3\2\2\2SQ\3\2\2\2ST\3\2\2\2T\17\3\2\2\2US\3\2\2\2V]\5")
        buf.write("\32\16\2W]\7\26\2\2X]\7$\2\2YZ\5\22\n\2Z[\5\24\13\2[]")
        buf.write("\3\2\2\2\\V\3\2\2\2\\W\3\2\2\2\\X\3\2\2\2\\Y\3\2\2\2]")
        buf.write("\21\3\2\2\2^_\t\3\2\2_\23\3\2\2\2`a\7%\2\2ab\7$\2\2b\25")
        buf.write("\3\2\2\2ch\5\30\r\2de\7\13\2\2ef\5\32\16\2fg\7\f\2\2g")
        buf.write("i\3\2\2\2hd\3\2\2\2hi\3\2\2\2i\27\3\2\2\2jk\t\4\2\2k\31")
        buf.write("\3\2\2\2lm\t\5\2\2m\33\3\2\2\2\13\37\64<>CHS\\h")
        return buf.getvalue()


class SentinelParser ( Parser ):

    grammarFileName = "Sentinel.g4"

    atn = ATNDeserializer().deserialize(serializedATN())

    decisionsToDFA = [ DFA(ds, i) for i, ds in enumerate(atn.decisionToState) ]

    sharedContextCache = PredictionContextCache()

    literalNames = [ "<INVALID>", "'rule'", "':'", "'when'", "'do'", "';'", 
                     "'not'", "'and'", "'or'", "'('", "')'", "'alert'", 
                     "'flagged'", "'decoyed'", "'analysed'", "'removed'", 
                     "'flagged_count'", "'blocked'", "'phase'", "','", "'has_pid'", 
                     "'connections'", "'port'", "'ports'", "'Sleep'", "'DeployDecoy'", 
                     "'Analyse'", "'Remove'", "'Restore'", "'BlockTraffic'", 
                     "'AllowTraffic'", "'host'", "'subnet'" ]

    symbolicNames = [ "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "NAME", "INT", "OP", "COMMENT", "WS" ]

    RULE_root = 0
    RULE_policy = 1
    RULE_condition = 2
    RULE_condition_exp = 3
    RULE_function = 4
    RULE_func_name = 5
    RULE_parameters = 6
    RULE_parameter = 7
    RULE_field = 8
    RULE_comparator = 9
    RULE_action = 10
    RULE_action_name = 11
    RULE_network_param = 12

    ruleNames =  [ "root", "policy", "condition", "condition_exp", "function", 
                   "func_name", "parameters", "parameter", "field", "comparator", 
                   "action", "action_name", "network_param" ]

    EOF = Token.EOF
    T__0=1
    T__1=2
    T__2=3
    T__3=4
    T__4=5
    T__5=6
    T__6=7
    T__7=8
    T__8=9
    T__9=10
    T__10=11
    T__11=12
    T__12=13
    T__13=14
    T__14=15
    T__15=16
    T__16=17
    T__17=18
    T__18=19
    T__19=20
    T__20=21
    T__21=22
    T__22=23
    T__23=24
    T__24=25
    T__25=26
    T__26=27
    T__27=28
    T__28=29
    T__29=30
    T__30=31
    T__31=32
    NAME=33
    INT=34
    OP=35
    COMMENT=36
    WS=37

    def __init__(self, input:TokenStream, output:TextIO = sys.stdout):
        super().__init__(input, output)
        self.checkVersion("4.9.3")
        self._interp = ParserATNSimulator(self, self.atn, self.decisionsToDFA, self.sharedContextCache)
        self._predicates = None




    class RootContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def EOF(self):
            return self.getToken(SentinelParser.EOF, 0)

        def policy(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(SentinelParser.PolicyContext)
            else:
                return self.getTypedRuleContext(SentinelParser.PolicyContext,i)


        def getRuleIndex(self):
            return SentinelParser.RULE_root

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterRoot" ):
                listener.enterRoot(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitRoot" ):
                listener.exitRoot(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitRoot" ):
                return visitor.visitRoot(self)
            else:
                return visitor.visitChildren(self)




    def root(self):

        localctx = SentinelParser.RootContext(self, self._ctx, self.state)
        self.enterRule(localctx, 0, self.RULE_root)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 27 
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            while True:
                self.state = 26
                self.policy()
                self.state = 29 
                self._errHandler.sync(self)
                _la = self._input.LA(1)
                if not (_la==SentinelParser.T__0):
                    break

            self.state = 31
            self.match(SentinelParser.EOF)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class PolicyContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def NAME(self):
            return self.getToken(SentinelParser.NAME, 0)

        def condition(self):
            return self.getTypedRuleContext(SentinelParser.ConditionContext,0)


        def action(self):
            return self.getTypedRuleContext(SentinelParser.ActionContext,0)


        def getRuleIndex(self):
            return SentinelParser.RULE_policy

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterPolicy" ):
                listener.enterPolicy(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitPolicy" ):
                listener.exitPolicy(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitPolicy" ):
                return visitor.visitPolicy(self)
            else:
                return visitor.visitChildren(self)




    def policy(self):

        localctx = SentinelParser.PolicyContext(self, self._ctx, self.state)
        self.enterRule(localctx, 2, self.RULE_policy)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 33
            self.match(SentinelParser.T__0)
            self.state = 34
            self.match(SentinelParser.NAME)
            self.state = 35
            self.match(SentinelParser.T__1)
            self.state = 36
            self.match(SentinelParser.T__2)
            self.state = 37
            self.condition(0)
            self.state = 38
            self.match(SentinelParser.T__3)
            self.state = 39
            self.action()
            self.state = 40
            self.match(SentinelParser.T__4)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ConditionContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def condition(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(SentinelParser.ConditionContext)
            else:
                return self.getTypedRuleContext(SentinelParser.ConditionContext,i)


        def condition_exp(self):
            return self.getTypedRuleContext(SentinelParser.Condition_expContext,0)


        def getRuleIndex(self):
            return SentinelParser.RULE_condition

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterCondition" ):
                listener.enterCondition(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitCondition" ):
                listener.exitCondition(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitCondition" ):
                return visitor.visitCondition(self)
            else:
                return visitor.visitChildren(self)



    def condition(self, _p:int=0):
        _parentctx = self._ctx
        _parentState = self.state
        localctx = SentinelParser.ConditionContext(self, self._ctx, _parentState)
        _prevctx = localctx
        _startState = 4
        self.enterRecursionRule(localctx, 4, self.RULE_condition, _p)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 50
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [SentinelParser.T__5]:
                self.state = 43
                self.match(SentinelParser.T__5)
                self.state = 44
                self.condition(5)
                pass
            elif token in [SentinelParser.T__8]:
                self.state = 45
                self.match(SentinelParser.T__8)
                self.state = 46
                self.condition(0)
                self.state = 47
                self.match(SentinelParser.T__9)
                pass
            elif token in [SentinelParser.T__10, SentinelParser.T__11, SentinelParser.T__12, SentinelParser.T__13, SentinelParser.T__14, SentinelParser.T__15, SentinelParser.T__16, SentinelParser.T__17]:
                self.state = 49
                self.condition_exp()
                pass
            else:
                raise NoViableAltException(self)

            self._ctx.stop = self._input.LT(-1)
            self.state = 60
            self._errHandler.sync(self)
            _alt = self._interp.adaptivePredict(self._input,3,self._ctx)
            while _alt!=2 and _alt!=ATN.INVALID_ALT_NUMBER:
                if _alt==1:
                    if self._parseListeners is not None:
                        self.triggerExitRuleEvent()
                    _prevctx = localctx
                    self.state = 58
                    self._errHandler.sync(self)
                    la_ = self._interp.adaptivePredict(self._input,2,self._ctx)
                    if la_ == 1:
                        localctx = SentinelParser.ConditionContext(self, _parentctx, _parentState)
                        self.pushNewRecursionContext(localctx, _startState, self.RULE_condition)
                        self.state = 52
                        if not self.precpred(self._ctx, 4):
                            from antlr4.error.Errors import FailedPredicateException
                            raise FailedPredicateException(self, "self.precpred(self._ctx, 4)")
                        self.state = 53
                        self.match(SentinelParser.T__6)
                        self.state = 54
                        self.condition(5)
                        pass

                    elif la_ == 2:
                        localctx = SentinelParser.ConditionContext(self, _parentctx, _parentState)
                        self.pushNewRecursionContext(localctx, _startState, self.RULE_condition)
                        self.state = 55
                        if not self.precpred(self._ctx, 3):
                            from antlr4.error.Errors import FailedPredicateException
                            raise FailedPredicateException(self, "self.precpred(self._ctx, 3)")
                        self.state = 56
                        self.match(SentinelParser.T__7)
                        self.state = 57
                        self.condition(4)
                        pass

             
                self.state = 62
                self._errHandler.sync(self)
                _alt = self._interp.adaptivePredict(self._input,3,self._ctx)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.unrollRecursionContexts(_parentctx)
        return localctx


    class Condition_expContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def function(self):
            return self.getTypedRuleContext(SentinelParser.FunctionContext,0)


        def comparator(self):
            return self.getTypedRuleContext(SentinelParser.ComparatorContext,0)


        def getRuleIndex(self):
            return SentinelParser.RULE_condition_exp

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterCondition_exp" ):
                listener.enterCondition_exp(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitCondition_exp" ):
                listener.exitCondition_exp(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitCondition_exp" ):
                return visitor.visitCondition_exp(self)
            else:
                return visitor.visitChildren(self)




    def condition_exp(self):

        localctx = SentinelParser.Condition_expContext(self, self._ctx, self.state)
        self.enterRule(localctx, 6, self.RULE_condition_exp)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 63
            self.function()
            self.state = 65
            self._errHandler.sync(self)
            la_ = self._interp.adaptivePredict(self._input,4,self._ctx)
            if la_ == 1:
                self.state = 64
                self.comparator()


        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class FunctionContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def func_name(self):
            return self.getTypedRuleContext(SentinelParser.Func_nameContext,0)


        def parameters(self):
            return self.getTypedRuleContext(SentinelParser.ParametersContext,0)


        def getRuleIndex(self):
            return SentinelParser.RULE_function

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterFunction" ):
                listener.enterFunction(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitFunction" ):
                listener.exitFunction(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitFunction" ):
                return visitor.visitFunction(self)
            else:
                return visitor.visitChildren(self)




    def function(self):

        localctx = SentinelParser.FunctionContext(self, self._ctx, self.state)
        self.enterRule(localctx, 8, self.RULE_function)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 67
            self.func_name()
            self.state = 68
            self.match(SentinelParser.T__8)
            self.state = 70
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            if (((_la) & ~0x3f) == 0 and ((1 << _la) & ((1 << SentinelParser.T__19) | (1 << SentinelParser.T__20) | (1 << SentinelParser.T__21) | (1 << SentinelParser.T__22) | (1 << SentinelParser.T__30) | (1 << SentinelParser.T__31) | (1 << SentinelParser.INT))) != 0):
                self.state = 69
                self.parameters()


            self.state = 72
            self.match(SentinelParser.T__9)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class Func_nameContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser


        def getRuleIndex(self):
            return SentinelParser.RULE_func_name

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterFunc_name" ):
                listener.enterFunc_name(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitFunc_name" ):
                listener.exitFunc_name(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitFunc_name" ):
                return visitor.visitFunc_name(self)
            else:
                return visitor.visitChildren(self)




    def func_name(self):

        localctx = SentinelParser.Func_nameContext(self, self._ctx, self.state)
        self.enterRule(localctx, 10, self.RULE_func_name)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 74
            _la = self._input.LA(1)
            if not((((_la) & ~0x3f) == 0 and ((1 << _la) & ((1 << SentinelParser.T__10) | (1 << SentinelParser.T__11) | (1 << SentinelParser.T__12) | (1 << SentinelParser.T__13) | (1 << SentinelParser.T__14) | (1 << SentinelParser.T__15) | (1 << SentinelParser.T__16) | (1 << SentinelParser.T__17))) != 0)):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ParametersContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def parameter(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(SentinelParser.ParameterContext)
            else:
                return self.getTypedRuleContext(SentinelParser.ParameterContext,i)


        def getRuleIndex(self):
            return SentinelParser.RULE_parameters

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterParameters" ):
                listener.enterParameters(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitParameters" ):
                listener.exitParameters(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitParameters" ):
                return visitor.visitParameters(self)
            else:
                return visitor.visitChildren(self)




    def parameters(self):

        localctx = SentinelParser.ParametersContext(self, self._ctx, self.state)
        self.enterRule(localctx, 12, self.RULE_parameters)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 76
            self.parameter()
            self.state = 81
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            while _la==SentinelParser.T__18:
                self.state = 77
                self.match(SentinelParser.T__18)
                self.state = 78
                self.parameter()
                self.state = 83
                self._errHandler.sync(self)
                _la = self._input.LA(1)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ParameterContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def network_param(self):
            return self.getTypedRuleContext(SentinelParser.Network_paramContext,0)


        def INT(self):
            return self.getToken(SentinelParser.INT, 0)

        def field(self):
            return self.getTypedRuleContext(SentinelParser.FieldContext,0)


        def comparator(self):
            return self.getTypedRuleContext(SentinelParser.ComparatorContext,0)


        def getRuleIndex(self):
            return SentinelParser.RULE_parameter

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterParameter" ):
                listener.enterParameter(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitParameter" ):
                listener.exitParameter(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitParameter" ):
                return visitor.visitParameter(self)
            else:
                return visitor.visitChildren(self)




    def parameter(self):

        localctx = SentinelParser.ParameterContext(self, self._ctx, self.state)
        self.enterRule(localctx, 14, self.RULE_parameter)
        try:
            self.state = 90
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [SentinelParser.T__30, SentinelParser.T__31]:
                self.enterOuterAlt(localctx, 1)
                self.state = 84
                self.network_param()
                pass
            elif token in [SentinelParser.T__19]:
                self.enterOuterAlt(localctx, 2)
                self.state = 85
                self.match(SentinelParser.T__19)
                pass
            elif token in [SentinelParser.INT]:
                self.enterOuterAlt(localctx, 3)
                self.state = 86
                self.match(SentinelParser.INT)
                pass
            elif token in [SentinelParser.T__20, SentinelParser.T__21, SentinelParser.T__22]:
                self.enterOuterAlt(localctx, 4)
                self.state = 87
                self.field()
                self.state = 88
                self.comparator()
                pass
            else:
                raise NoViableAltException(self)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class FieldContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser


        def getRuleIndex(self):
            return SentinelParser.RULE_field

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterField" ):
                listener.enterField(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitField" ):
                listener.exitField(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitField" ):
                return visitor.visitField(self)
            else:
                return visitor.visitChildren(self)




    def field(self):

        localctx = SentinelParser.FieldContext(self, self._ctx, self.state)
        self.enterRule(localctx, 16, self.RULE_field)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 92
            _la = self._input.LA(1)
            if not((((_la) & ~0x3f) == 0 and ((1 << _la) & ((1 << SentinelParser.T__20) | (1 << SentinelParser.T__21) | (1 << SentinelParser.T__22))) != 0)):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ComparatorContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def OP(self):
            return self.getToken(SentinelParser.OP, 0)

        def INT(self):
            return self.getToken(SentinelParser.INT, 0)

        def getRuleIndex(self):
            return SentinelParser.RULE_comparator

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterComparator" ):
                listener.enterComparator(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitComparator" ):
                listener.exitComparator(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitComparator" ):
                return visitor.visitComparator(self)
            else:
                return visitor.visitChildren(self)




    def comparator(self):

        localctx = SentinelParser.ComparatorContext(self, self._ctx, self.state)
        self.enterRule(localctx, 18, self.RULE_comparator)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 94
            self.match(SentinelParser.OP)
            self.state = 95
            self.match(SentinelParser.INT)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ActionContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def action_name(self):
            return self.getTypedRuleContext(SentinelParser.Action_nameContext,0)


        def network_param(self):
            return self.getTypedRuleContext(SentinelParser.Network_paramContext,0)


        def getRuleIndex(self):
            return SentinelParser.RULE_action

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterAction" ):
                listener.enterAction(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitAction" ):
                listener.exitAction(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitAction" ):
                return visitor.visitAction(self)
            else:
                return visitor.visitChildren(self)




    def action(self):

        localctx = SentinelParser.ActionContext(self, self._ctx, self.state)
        self.enterRule(localctx, 20, self.RULE_action)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 97
            self.action_name()
            self.state = 102
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            if _la==SentinelParser.T__8:
                self.state = 98
                self.match(SentinelParser.T__8)
                self.state = 99
                self.network_param()
                self.state = 100
                self.match(SentinelParser.T__9)


        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class Action_nameContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser


        def getRuleIndex(self):
            return SentinelParser.RULE_action_name

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterAction_name" ):
                listener.enterAction_name(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitAction_name" ):
                listener.exitAction_name(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitAction_name" ):
                return visitor.visitAction_name(self)
            else:
                return visitor.visitChildren(self)




    def action_name(self):

        localctx = SentinelParser.Action_nameContext(self, self._ctx, self.state)
        self.enterRule(localctx, 22, self.RULE_action_name)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 104
            _la = self._input.LA(1)
            if not((((_la) & ~0x3f) == 0 and ((1 << _la) & ((1 << SentinelParser.T__23) | (1 << SentinelParser.T__24) | (1 << SentinelParser.T__25) | (1 << SentinelParser.T__26) | (1 << SentinelParser.T__27) | (1 << SentinelParser.T__28) | (1 << SentinelParser.T__29))) != 0)):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class Network_paramContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser


        def getRuleIndex(self):
            return SentinelParser.RULE_network_param

        def enterRule(self, listener:ParseTreeListener):
            if hasattr( listener, "enterNetwork_param" ):
                listener.enterNetwork_param(self)

        def exitRule(self, listener:ParseTreeListener):
            if hasattr( listener, "exitNetwork_param" ):
                listener.exitNetwork_param(self)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitNetwork_param" ):
                return visitor.visitNetwork_param(self)
            else:
                return visitor.visitChildren(self)




    def network_param(self):

        localctx = SentinelParser.Network_paramContext(self, self._ctx, self.state)
        self.enterRule(localctx, 24, self.RULE_network_param)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 106
            _la = self._input.LA(1)
            if not(_la==SentinelParser.T__30 or _la==SentinelParser.T__31):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx



    def sempred(self, localctx:RuleContext, ruleIndex:int, predIndex:int):
        if self._predicates == None:
            self._predicates = dict()
        self._predicates[2] = self.condition_sempred
        pred = self._predicates.get(ruleIndex, None)
        if pred is None:
            raise Exception("No predicate with index:" + str(ruleIndex))
        else:
            return pred(localctx, predIndex)

    def condition_sempred(self, localctx:ConditionContext, predIndex:int):
            if predIndex == 0:
                return self.precpred(self._ctx, 4)
         

            if predIndex == 1:
                return self.precpred(self._ctx, 3)
         




