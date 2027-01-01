# Exam planner stage 3: notes

- Make is one thing in two places: the calendar's button and the chat's card. Both come to `plan/making.py`, which comes to `exams/make.py` as the exam page does.
- The AI can offer a card and can read what came out. It has no tool that changes the settings or makes anything.
- What came out is counts and plain sentences. The AI's copy (`outcome.for_ai`) leaves out the duties of access rooms and says only that something was left out.
- The settings have a revision. A page or a card that was opened before someone else's change is refused and says who changed them.
- A paper with no time stops Make, the rule the exam page always had. The plan first said otherwise.
- Make is not something Undo takes back: the next Make replaces it. A change of the settings by the chat can be taken back line by line.
- Walked in a browser with the practice helper and a made-up school, 1280 and 390 wide: missing first, rooms by card, a paper placed, Make by the card and by the button, what came out, taken back, changed since.
- Not tried on the live site: it has no exam rooms yet, and the settings are shared by every exam.
- The review found that an access room's short duty could be told to the AI after the settings changed, and that a name could go uncoded when its person had just left. Both are fixed: changed since Make, the AI hears of no duty; and who saved last is said to the person only.
- Left as they are: a settings step one part of which can no longer be put back is refused whole; two Makes in one second answer "That is how it is already."; the calendar's Open links stay in the same tab; an exam that may not change has only "All details" on its bar; a reason such as "on another duty then" also counts duties made longer by extra time, without saying who or how many.
