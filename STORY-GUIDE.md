# How to write a story that people watch to the end

For everybody who writes a `plan.json`: you, or an assistant such as Antigravity. The studio can build, light and film almost anything. It cannot save a plot that nobody waits for. **So the plot comes first, and the pictures after it.**

## 1. Fill in this sentence before the first line

> **WHO** wants **WHAT** today, and what they are afraid to lose (**STAKES**), **BUT** …, **SO** …, **BUT** …, **UNTIL** …

A boy wants his lost duck, **but** the robot he asks has never seen it, **so** it guesses, very sure, **but** every guess is wrong, **until** grandmother looks and the boy asks the one right question.

Arc: **setup → conflict → escalation → turning point → climax → payoff**. Plant one small motif (an object, gesture, or phrase) early and bring it back changed at the end so the central dramatic question is resolved.

If nobody wants anything, it is not a story yet, however true and clever the lines are. Put the sentence into the plan as `"engine"`.

## 2. To explain something, do not explain it

People do not watch explanations. They remember what happened to somebody. Let the subject be **the reason why something goes wrong** for somebody we like.

| Lecture (nobody waits for the next line) | Story (the same subject) |
|---|---|
| Everyone thinks I have a real brain. I really don't. | Yesterday, I lied to a little boy. Three times. |
| I pack millions of word patterns in one suitcase. | I had never seen his duck. But I had read a million stories about ducks. |
| Sometimes I sound confident even when I guess wrong. | So I said: “In the pond.” – He ran. – No duck. |
| So use me wisely. We make a great team. | “Do you know? Or do you guess?” |

The right column is `my-stories/i-lied-to-a-little-boy.json`. Take only the one thing about the subject that people get wrong, and leave out the rest.

## 3. The parts

1. **First line, at most 9 words**: a confession, a clock, a contradiction, a threat to something we love. It leaves something open. A line that answers itself has let the viewer go.
2. **First picture**: trouble, already happening. A guilty face, somebody running in, a light that goes out.
3. **Lines 2 and 3**: who this is and what they want, in the plainest words.
4. **The chain**: every scene happens *because of* the one before. If two scenes can change places, one is not part of the story. Three tries, each one worse, are stronger than one.
5. **The turn**, at about two thirds: a `"pause"` before it, few words, a close-up, perhaps `"effect": "punch"` (the camera steps closer on the `"strong"` word).
6. **The end** answers the first line and teaches nothing. No “remember”, no “so use it wisely”.

## 4. The telling

- Two or three lines of 1 to 4 words are welcome between longer ones, above all at the turn and the end, as long as a stranger knows who and what is meant. “He ran.” and “No duck.” are good. “Swollen hands.” is bad.
- **Characters say the most important sentences themselves.** They get their own voice, and their mouth follows it:
  ```json
  {"say": "She said: “Eat. It is hot only once.”", "speaker": "ammamma"}
  ```
  What stands in quotation marks is said by the speaker, the rest by the narrator. Without quotation marks the whole line is the speaker's. Two to four such lines in a video are enough. `"narrator": "bot"` at the top says that one of the players tells the story: then both are the same voice. `"voices": {"raju": "story:6"}` chooses a voice by hand.
- `"acting"` says how the line is said, and changes with the feeling.
- **Every line of dialogue does a job**: reveal character, advance the plot, or change a relationship. Never describe what the viewer can already see on screen, and never add filler lines.
- **Multilingual stories** (Telugu, Hindi, Tamil, English): keep everyday spoken speech with natural English code-switched words in English letters. English-only filler and fragment checks are never applied to Indic scripts.

## 5. Words and pictures

- What is named must be seen. “His phone” is in his hand.
- The picture says what the words leave out. “She was fine.” while she hides her face.
- A face changes on a word: `"then": {"on": "Three", …}`.
- During an important sentence, the face of the listener is as strong as the speaker's.
- Two or three characters who stay. Nobody can care about somebody who is there for four seconds.

## 6. Let the studio check it

```
cmd /c STUDIO.bat check-plan my-stories/my-story.json --look
```

Lines that begin with `STORY` name the weak points: `HOOK`, `LECTURE`, `CHAIN`, `RHYTHM`, `TURN`, `END`, `CAST`, `FACE`, `VOICES`, `PICTURE`. Repair the plot until at most one or two are left that you can justify. A rule may be broken on purpose, never by accident. No `STORY` line does not mean that the story is good. It means that it has none of the usual mistakes.

Then look at the pictures **without reading the lines**. Could a stranger tell what happens? Where not, stage that scene again.
