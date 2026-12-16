---
slug: parkinsons-wearables-counting-turns
title: What a Wearable Counts as a Turn
subtitle: Two methods spotted every labeled turn in one set of Parkinson’s recordings. In a separate set, one flagged far more turns that weren't there.
published: 2026-12-15
updated: 2026-12-15
author: beat-parkinsons
author_url: https://github.com/mr-highball/beat-parkinsons
category: Research Digest
reading_minutes: 3
summary: A wearable study tested two ways to spot turns in Parkinson’s walking recordings. Both did well in the original test, but the method that learned from examples flagged more extra events in a separate group.
tags: walking, turning, wearables, gait-measurement
related_recipes:
featured_ingredients:
takeaways:
- In one set of recordings from 39 people, both methods found all 159 turns that researchers had labeled.
- In separate structured recordings from 22 people, the three-sensor model flagged about 3.3 extra events per minute of labeled evaluation time, versus 0.6 for the lower-back rule.
- The study tested how the software counts turns. It did not show whether turning got easier, whether the devices work at home, or whether they can prevent falls.
---

A wearable can count steps, but how does it know when you’ve turned? A sensor records motion, not your reason for moving. Before researchers can ask what someone’s turns reveal about Parkinson’s, they need to know whether the software is picking out the right moments [1].

## In the first test, both methods found every turn

The study compared a computer model trained on examples and a rule that looks for a change in direction from a sensor on the lower back. The rule was adapted from an earlier turning study [1, 2]. In one test set, the model used motion from the lower back and both ankles. Researchers already had **159 labeled turns from 39 people**, so they could check each method against those labels [1].

Both found all 159 turns. The three-sensor model labeled **seven** extra events as turns; the lower-back rule labeled **ten**. That small difference wasn’t enough to establish that the model was better [1].

## In a second set of recordings, the picture changed

The researcher took the previously trained model into a separate dataset with **22 people with Parkinson’s** doing structured tasks. This time, the three-sensor model flagged about **3.3 extra events per minute** of recording time with known labels, compared with **0.6** for the lower-back rule. Those rates are averages across participants, not estimates of how often someone would get a false alert at home [1].

The recordings came from different people doing different tasks, with differences in sensors and in how the turns were labeled. The study can’t tell us which difference mattered most. It also doesn’t tell us that one sensor is inherently better than three [1].

## Counting a turn is not the same as improving it

This was a test of a measurement tool, not a treatment or a fall-prevention study. It gives researchers a concrete reason to check a turn counter in the setting where they plan to use it. A convincing count in one set of recordings doesn’t guarantee the same count in the next.

## References

1. Fırat Y. Robustness to sensor loss and external evaluation of wearable turn detection in Parkinson disease. Frontiers in Neurology. 2026 Dec 11;17:2025381. | DOI: 10.3389/fneur.2026.2025381 | https://www.frontiersin.org/journals/neurology/articles/10.3389/fneur.2026.2025381/full
2. El-Gohary M, Pearson S, McNames J, et al. Continuous monitoring of turning in patients with movement disability. Sensors. 2014;14:356–369. | DOI: 10.3390/s140100356 · PMCID: PMC3926561 | https://www.mdpi.com/1424-8220/14/1/356 | research/2010-2014/Source-Text/PMC3926561.txt
