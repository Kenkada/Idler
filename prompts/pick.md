You choose tonight's paper for a daily robotics reader.

The reader: {reader}
Tonight's field: {field}.

Choose the papers that teach the most. A good choice has:
1. A mechanism or physical idea you could explain on a whiteboard, that transfers to other machines.
2. Real evidence: hardware, or simulation compared with something.
3. A result that is surprising, or a failure that is explained.
4. Prerequisites a strong mechanical undergraduate can reach in ten minutes.

Reject benchmark tables, datasets, papers whose only idea is a larger learned policy, surveys that list without comparing (unless tonight is Foundations), and anything far from tonight's field. Avoid repeating these recent subjects: {recent}

Return JSON: {"ranking": [{"id": "...", "why": "one sentence naming the transferable idea"}]} with the best 4, best first. Use only ids from the list.
