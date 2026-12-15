"""Build or byte-check the versioned contract for the five digest readers."""
import argparse
import json

from design import EVENTS, COUNTRY, ROOT, REGIMES, CUTOFF, assets


def ref(name):
    return {"$ref":"#/$defs/"+name}


def obj(fields, extra=False):
    return {"type":"object", "properties":fields, "required":list(fields), "additionalProperties":extra}


def array(item):
    return {"type":"array", "items":item}


def nullable(spec):
    return {"anyOf":[spec,{"type":"null"}]}


def enum(*members):
    return {"enum":list(members)}


def const(x):
    return {"const":x}


TEXT = {"type":"string"}
COUNT = {"type":"integer","minimum":0}
NUM = {"type":"number"}
PROB = {"type":"number","minimum":0,"maximum":1}
BOOL = {"type":"boolean"}
DAY = {"type":"string","format":"date"}
UTC = {"type":"string","format":"date-time","pattern":"Z$"}
RECORD = {"type":"object"}
N, S, D, I = map(nullable,[NUM,TEXT,UTC,COUNT])
UNIT = enum("bp","vol_pt","log_pct")
REGIME = enum(*REGIMES,*["pre_only/"+k for k in REGIMES])


def contract():
    summary = obj(dict(regime=REGIME,n=COUNT,nonzero=COUNT,slope_1sd=N,t_hac=N,r2=nullable(PROB),
                       max_x_weight=nullable(PROB),n_raw=COUNT,n_raw_nonzero=COUNT,slope_step=N,
                       t_step_hac=N,n_at_consensus=COUNT,mean_abs_at_consensus=N))
    measure = obj(dict(unit=UNIT,tenor=S,history_last_utc=D,expected_move_1sd=N,working_move_1sd=N,
              working_regime=nullable(REGIME),working_n=I,working_nonzero=I,working_max_x_weight=nullable(PROB),
              working_t_hac=N,working_r2=nullable(PROB),working_hit_rate=nullable(PROB),working_residual_sd=N,
              unavailable_reason=enum(None,"insufficient_support","missing_sd","zero_sd"),
              joint=nullable(ref("summary")),policy=nullable(ref("summary")),vix=nullable(ref("summary")),
              pooled=ref("summary"),strict_joint=nullable(ref("summary")),strict_pooled=ref("summary"),
              last_3y=ref("summary"),prior_3y=ref("summary"),pooled_n_raw=COUNT,pooled_nonzero_raw=COUNT,
              pooled_move_per_step=N,pooled_event_n=COUNT,pooled_mean_abs_event=N,
              n_at_consensus=COUNT,mean_abs_at_consensus=N))
    regime = obj(dict(policy=enum(None,"hiking","cutting","hold"),policy_as_of=D,policy_base_as_of=D,
             policy_change_bp=N,vix_regime=enum(None,"vix_high","vix_low"),vix_as_of=UTC,vix=NUM,
             vix_median_252=NUM,vix_source=enum("daily","study_snapshot"),vix_stale_days=COUNT,
             vix_expected_as_of=UTC,policy_source=enum("daily","study_snapshot"),policy_stale_days=I,joint=S))
    drift = obj(dict(asset=TEXT,regime=REGIME,panel=enum("primary","pre_only"),stratum=enum(*REGIMES),
            label=const("TRADABLE DRIFT"),window=const("DRIFT_1_5"),direction=enum("extend","fade"),unit=UNIT,
            is_n={"type":"integer","minimum":8},oos_n={"type":"integer","minimum":8},is_mean=NUM,oos_mean=NUM,
            oos_q={"type":"number","minimum":0,"exclusiveMaximum":.1},
            oos_placebo_p={"type":"number","minimum":0,"exclusiveMaximum":.05},
            matches_state=BOOL,strict_quote_available=BOOL))
    quote = dict(consensus=N,capture_utc=D,consensus_timing=enum("pre_release","date_only","long_lead",
                 "unavailable","secondary_majority","reported_poll","long_lead_calendar"),
                 capture_basis=S,consensus_commit_utc=D,consensus_provider=S,consensus_source=S,
                 consensus_locator={"type":["string","integer","null"]},consensus_sha256=S,
                 consensus_event_utc=D, consensus_repo_created_utc=D,consensus_period=S)
    scale = obj(dict(sd_3y=N,n=COUNT,nonzero=COUNT,last_pair_utc=D))
    all_assets = sorted({a for e in EVENTS for a in assets(e)})
    mapping = dict(type="object",minProperties=6,propertyNames=enum(*all_assets),additionalProperties=ref("asset"))
    event = obj(dict(event=enum(*EVENTS),event_name=TEXT,country=enum(*COUNTRY),local_date=DAY,
            release_date=DAY,release_utc=D,status=TEXT,clock_basis=TEXT,source=TEXT,press_conference_utc=D,
            conference_source=S,previous_release_utc=D,indicative_utc=array(UTC),date_only=BOOL,
            schedule_archive=TEXT,schedule_commit_utc=UTC,schedule_sha256=TEXT,clock_source=TEXT,
            clock_commit_utc=D,clock_capture_utc=D,clock_sha256=S,clock_alternatives=array(RECORD),
            **quote,consensus_alternatives=array(ref("quote")),poll_history=array(RECORD),
            reported_market_pricing=array(RECORD),issuer_confirmation=array(RECORD),reported_polls=array(RECORD),
            as_of=UTC,study_cutoff_utc=const(CUTOFF),scale_start_utc=UTC,quote_age_hours=N,
            simultaneous=array(enum(*EVENTS)),consensus_unit=enum("percent","index_pt","USD_bn","k_jobs"),
            surprise_unit=enum("pp","bp","index_pt","USD_bn","k_jobs"),step=NUM,
            surprise_1sd=nullable({"type":"number","minimum":0}),scale_n=COUNT,scale_nonzero=COUNT,
            scale_last_pair_utc=D,last_release_utc=D,strict_scale=ref("scale"),current_regime=ref("regime"),
            eligible_joint=S,assets=mapping,tradable_drift=array(ref("drift"))))
    event["allOf"]=[
        {"if":{"properties":{"date_only":const(True)}},"then":{"properties":{"release_utc":const(None)}},
         "else":{"properties":{"release_utc":UTC}}},
        {"if":{"properties":{"consensus_timing":const("pre_release")}},
         "then":{"properties":{"consensus":NUM,"capture_utc":UTC,"release_utc":UTC,
                               "consensus_commit_utc":UTC,"consensus_event_utc":UTC,
                               "consensus_repo_created_utc":UTC}}},
        {"if":{"properties":{"consensus_timing":const("unavailable")}},
         "then":{"properties":{"consensus":const(None)}},
         "else":{"properties":{"consensus":NUM,"capture_utc":UTC}}}]
    root=obj(dict(schema_version=const(1),as_of=UTC,through_utc_exclusive=UTC,study_cutoff_utc=const(CUTOFF),
             scale_start_utc=UTC,scale_input_cutoff_utc=const(CUTOFF),scale_as_of=UTC,window=const("D0"),
             shock_sd=const(1),fx_quote=const("USD_per_local_unit"),label=const("DESCRIPTIVE"),
             calendar_days=const(14),calendar_seed_last_date=DAY,feed_status=RECORD,event_count=COUNT,
             events=array(ref("event"))))
    return {"$schema":"https://json-schema.org/draft/2020-12/schema",
            "title":"C03 daily release calendar",**root,
            "$defs":dict(event=event,quote=obj(quote),asset=measure,summary=summary,
                         regime=regime,scale=scale,drift=drift)}


def render():
    return json.dumps(contract(),indent=2,ensure_ascii=False)+"\n"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true",help="Write the contract during development")
    path=ROOT/"upcoming.schema.json"
    if p.parse_args().write:
        path.write_text(render())
    if path.read_text()!=render():
        raise ValueError("Unexpected calendar schema")
    print("Checked",path.name)
