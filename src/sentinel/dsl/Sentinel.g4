grammar Sentinel;

root: policy+ EOF;

policy: 'rule' NAME ':' 'when' condition 'do' action ';' ;

NAME:[A-Za-z_][A-Za-z_0-9]*;

condition: 'not' condition|condition 'and' condition|condition 'or' condition|
        '('condition')'|condition_exp;
condition_exp: function comparator?;
function: func_name '(' parameters? ')';
func_name: 'alert' |'flagged'|'decoyed' |  'analysed' | 'removed' |
         'flagged_count' | 'blocked' | 'phase';
parameters: parameter (',' parameter)*;
parameter: network_param | 'has_pid' | INT | field comparator;
field: 'connections' |'port'|'ports';
comparator: OP INT;
INT: [0-9]+;
OP : '>=' | '<=' | '==' | '>' | '<' ;

action: action_name ('(' network_param ')')?;
action_name:'Sleep'|'DeployDecoy'|'Analyse'|'Remove'|'Restore'|'BlockTraffic'|'AllowTraffic'; 
network_param: 'host' | 'subnet';

COMMENT: '#' ~[\r\n]* -> skip;
WS: [ \r\t\n]+ -> skip;