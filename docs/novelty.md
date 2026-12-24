# What already exists

Checked on 24 December 2026. Three tools were installed and given the same synthetic cohort of 5,000 rows, in which 37% of people aged 75 or older have no lab value against 7% of the rest. The scripts are in [showcase/novelty](../showcase/novelty).

mlinspect 0.0.1.dev0 is the closest relative and deserves the credit for the idea. It finds dropped rows by itself and compares groups. It needs Python 3.10 with pandas 1.5.3, was last changed in February 2024, and runs a script by rewriting it. `pip install mlinspect` failed on Python 3.12. To run it we installed its other dependencies and replaced scikeras and pygraphviz with empty stand-ins, since neither is involved in these checks.

Its `SimilarRemovalProbabilitiesFor` check caught the loss of the elderly, at a ratio of 5.7. It compares two observed rates and has no interval, so small groups set it off. On 40 frames of 600 rows with values missing purely at random, it raised 23 alarms. whosgone raised 1 on the same frames. Its other check, `NoBiasIntroducedFor`, raised none of those false alarms, but at its default threshold it did not mention the elderly either. It did object to `b[b['sex'] == 'F']`, a filter on sex that was the point of the line.

TracePipe 0.4.2 also follows pandas without help and can tell the story of a single row. On this cohort it reported 501 rows lost to `dropna` and called the pipeline healthy. It does not compare the lost rows with the others.

equiflow 0.1.10 draws an equity-focused flow diagram and computes standardised mean differences between steps. Every exclusion has to be passed to it by hand, and its diagram needs the Graphviz program, which was not on the test machine. It gave the age groups a difference of 0.12 after the drop.

We read the documentation of dtrackr for R, selecta for R and the CohortTracker in ehrapy but did not run them. dtrackr follows a dplyr pipeline and draws the flowchart. CohortTracker is called once per step.

So the difference in one sentence is this. mlinspect reruns a whole script on old versions and flags any ratio above two, while whosgone watches live code on current pandas, asks whether a gap is larger than chance, names the line and the column behind it, and draws the flow diagram.
