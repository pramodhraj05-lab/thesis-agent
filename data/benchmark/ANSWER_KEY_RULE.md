# Answer key rule

This file explains how the expected articles in `tasks.json` were chosen.

## The rule

An article is included in the answer key only if its text **directly imposes the obligation** that the scenario triggers.

1. **Direct, not related.** An article that is about the same topic but does not itself require the measure is not included. Example: GDPR Art. 9 (health data is a special category) is not included for a pure security scenario, because the security duty comes from GDPR Art. 32.
2. **Most specific article.** When a general and a specific article both apply, the specific one is used. Example: breach notification uses GDPR Art. 33, not the general security principle.
3. **Article level.** Answers are scored at the level of the article number (e.g. "GDPR Art. 33"), not paragraph or point.
4. **Three laws only.** Only GDPR, NIS2 and the EU AI Act are in scope.
5. **Justified by the text.** Every expected article has a one-line reason in the `reasons` field of `tasks.json`, based on the official text of the law.
6. **Fixed before testing.** The answer key for T01 to T05 was fixed before any results were seen and was not changed afterwards. T06 to T30 were written and fixed before the first experiment run on them.

## Known limitation

The answer key was created by a single researcher. A second independent reviewer would further strengthen validity. Some articles outside the key may be arguably relevant (for example AI Act Art. 73 for T03), which can lower measured precision. This is reported as a limitation.
