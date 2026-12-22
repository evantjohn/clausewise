import type {Action} from './types';
import {actionLabel} from './types';
import {Icon,type IconName} from './Icon';
export const actionIcon:Record<Action,IconName>={accept:'check',counter:'swap',escalate:'alert',reject:'close'};
/** One semantic action treatment; labels and icons carry meaning without colour. */
export function ActionLabel({action,prefix='',compact=false}:{action:Action;prefix?:string;compact?:boolean}){
 return <span className={`action-label action-${action}${compact?' compact':''}`}><Icon name={actionIcon[action]} size={compact?11:14}/>{prefix&&<span className="action-prefix">{prefix}</span>}<strong>{actionLabel(action)}</strong></span>;
}
