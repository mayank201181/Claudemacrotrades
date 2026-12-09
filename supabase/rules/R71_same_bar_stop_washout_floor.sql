-- R71 proposed 9 Dec 2026 via dash.propose_rule (owner decisions on the two open points of the whole-desk review);
-- applies Sun 13 Dec 20:00 SGT unless opposed. The body is in dash.rules (rid R71): a bar carrying both target and
-- stop books R at the stop (tagged indeterminate, out of the p calibration only), and R65's 1.5 ATR stop floor
-- applies to washout cards (spec 4.11 stop 1.0 -> 1.5 ATR; target band unchanged).
select rid, status, apply_after from dash.rules where rid = 'R71';
