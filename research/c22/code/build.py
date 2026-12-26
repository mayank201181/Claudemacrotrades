"""Offline C22 replay from the committed public extracts. Regenerates inputs.csv."""
from crosschecks import weekly, gdp_precision
from evidence import evidence
from figures import figures
from markets import markets
from packets import attribution
from questions import questions
from replay import replay
from report import report
from sensitivities import build as sensitivities
from survey_audit import audit
from vintages import verify


def main():
    if not __debug__:
        raise RuntimeError('Run with Python assertions enabled for the data checks.')
    for step in [verify, weekly, gdp_precision, replay, evidence, questions, audit, markets,
                 sensitivities, attribution, report, figures]:
        print('Running', step.__module__, step.__name__, flush=True)
        step()
    print('C22 replay complete.')


if __name__ == '__main__':
    main()
