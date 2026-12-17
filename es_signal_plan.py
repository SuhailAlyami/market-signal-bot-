"""Complete causal ES rule plans; research performance remains unvalidated."""
from datetime import datetime
import math

from hunter_research import DEFAULT_PARAMS
from strategy_rules import features as causal_features,VERSION


def complete_plan(event, frame, tick_size=0.25, cost_points=None, now=None):
    if event.get('symbol') not in ('ES', 'ES=F','SPX') or event.get('state') != 'TRIGGER':
        return None, 'not_confirmed_es'
    try:
        # Use only the event's completed bar and its past, never later/partial bars.
        end = datetime.fromisoformat(event['bar_end'])
        if end.tzinfo is None: return None, 'naive_bar_time'
        import pandas as pd
        start = pd.Timestamp(end)-pd.Timedelta(minutes=1)
        index = frame.index.get_loc(start)
        features = causal_features(frame, index)
        if features is None: return None, 'insufficient_causal_history'
        sign = 1 if event['direction']=='UP' else -1 if event['direction']=='DOWN' else 0
        if not sign: return None, 'invalid_direction'
        atr = float(features['atr']); price = float(features['close'])
        if now is not None:
            from zoneinfo import ZoneInfo
            local = now.astimezone(ZoneInfo('America/New_York'))
            minutes = local.hour * 60 + local.minute
            # No new SPX 0DTE plan in the final 15 minutes and no ES plan
            # outside regular hours; close-hunting needs its own protocol.
            if event['symbol'] == 'SPX' and minutes >= 15 * 60 + 45:
                return None, 'spx_close_cutoff'
            if event['symbol'] != 'SPX' and not 9 * 60 + 30 <= minutes < 16 * 60:
                return None, 'outside_regular_hours'
        level = event.get('level')
        if isinstance(level, (int, float)) and math.isfinite(level) and atr > 0:
            if sign * (price - float(level)) > atr:
                return None, 'entry_extended_beyond_1atr' 
        if (not all(math.isfinite(x) and x>0 for x in (atr,price)) or
            features['rvol'] < DEFAULT_PARAMS['rvol'] or
            sign*features['trend_5'] <= DEFAULT_PARAMS['trend'] or
            sign*features['trend_15'] < 0 or sign*features['move'] <= 0):
            return None, 'confirmation_filters_failed'
        stop = float(event['invalidation'])
        if not math.isfinite(tick_size) or tick_size<=0:return None,'invalid_tick_size'
        low = math.floor((price-0.05*atr)/tick_size)*tick_size
        high = math.ceil((price+0.05*atr)/tick_size)*tick_size
        stop = (math.floor(stop/tick_size) if sign>0 else math.ceil(stop/tick_size))*tick_size
        risk = high-stop if sign>0 else stop-low
        # A one-point underlying cost is the minimum stress for SPX-option
        # translation; ES futures use half a point.  Require the first 1R
        # target to retain at least half its gross reward after that cost.
        # This is a no-trade filter, not evidence of a predictive edge.
        if cost_points is None:
            cost_points = 1.0 if event['symbol'] == 'SPX' else 0.5
        if not math.isfinite(cost_points) or cost_points < 0:
            return None, 'invalid_cost_points'
        if not tick_size <= risk <= 2*atr or risk < 2*cost_points or not (stop<low if sign>0 else stop>high):
            return None, 'risk_or_entry_invalid'
        anchor = high if sign>0 else low
        targets = [anchor+sign*risk, anchor+sign*2*risk]
        if min(targets)<=0: return None,'nonpositive_target'
        return {**event, 'symbol':'SPX' if event['symbol']=='SPX' else 'ES=F', 'signal_status':'COMPLETE',
            'notify_eligible':True,'analysis_only':True,'research_readiness':'NOT_READY',
            'entry_zone':[low,high],'stop_loss':stop,'targets':targets,
            'risk_points':risk,'cost_points_assumed':cost_points,
            'net_reward_risk_at_targets':[(risk-cost_points)/risk,(2*risk-cost_points)/risk],
            'break_even_win_rate_at_1r_after_cost':(risk+cost_points)/(2*risk),
            'reason': ('تأكيد إغلاقين خلف المستوى بهامش 0.1 ATR؛ '
                       f"حجم نسبي {features['rvol']:.2f} واتجاه 5 و15 دقيقة متوافق. "
                       'الدخول ±0.05 ATR، والهدفان 1R و2R؛ قاعدة تجريبية غير مثبتة الأداء.'),
            'rule_version':VERSION,'plan_atr':atr}, None
    except (KeyError,ValueError,TypeError,OverflowError):
        return None,'incomplete_or_invalid_plan_inputs'
