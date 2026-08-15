This was created by an LLM with instruction from me. 
I do not claim to have 'created' it. 
Use it if you want, I do not give a shit.



# BLACKJACK TEACHING SIMULATOR

This is Blackjack game.

But also it teach you how to play Blackjack.

You play game.

Computer give card.

You say **Hit**, **Stand**, **Double**, or **Split**.

Then computer tell you if you did good or did stupid thing.

It use fake money.

No real money.

---

# WHAT IS THIS

This is a Blackjack learning program made in Python.

It have:

* Blackjack game
* Card deck
* Multiple decks
* Fake money
* Betting
* Hit
* Stand
* Double
* Split
* Blackjack
* Dealer
* Basic strategy tutor
* Strategy explanation
* Game history
* Save game
* Load game
* Debug stuff
* Game log

The program use Tkinter.

No big extra Python package needed.

Python already have Tkinter normally.

---

# HOW TO START

You need:

**Python 3.10 or newer**

Then run:

```text
python Blackjack.py
```

If that does not work, try:

```text
py Blackjack.py
```

The game window should open.

If it does not open, something is wrong with Python or Tkinter.

---

# HOW TO PLAY

Very simple.

First start a round.

You get 2 cards.

Dealer get 2 cards.

You can see 1 dealer card.

The other dealer card is hidden.

Then you decide what to do.

---

# HIT

**Hit** means:

> Give me another card.

You press Hit when you want more card.

Example:

You have:

```text
10 + 5 = 15
```

You Hit.

You get:

```text
4
```

Now:

```text
10 + 5 + 4 = 19
```

Good.

But if you get:

```text
10 + 5 + 9 = 24
```

You are bust.

You lose.

---

# STAND

**Stand** means:

> I am done. No more card.

Example:

You have:

```text
10 + 8 = 18
```

You think 18 is good.

Press Stand.

Then dealer plays.

---

# DOUBLE

**Double** means:

> Put more money in and get ONE more card.

This is more risky.

But sometimes it is very good.

Example:

You have:

```text
6 + 5 = 11
```

Dealer has a weak card.

The tutor may say:

```text
DOUBLE
```

You put more fake money in.

You get one card.

Then your hand is finished.

---

# SPLIT

Split is for pairs.

Example:

```text
8 + 8
```

You can split this into two hands.

You now have:

```text
Hand 1: 8
Hand 2: 8
```

Each hand get another card.

This gives you two chances.

The game supports multiple splits, up to the configured maximum.

---

# THE TUTOR

This is the important part.

The game is not just Blackjack.

It watches your choices.

It compares your choice with its basic strategy.

If you do good:

```text
You did the right thing.
```

If you do bad:

```text
Basic strategy preferred Hit.
```

Then it tell you why.

The tutor looks at:

* Your cards
* Your total
* If the hand is Hard
* If the hand is Soft
* If you have a Pair
* Dealer visible card
* What moves are legal

So it is trying to teach you.

---

# BASIC IDEA OF STRATEGY

Very dumb version:

Dealer showing:

```text
2 3 4 5 6
```

Dealer is usually weak.

Dealer showing:

```text
7 8 9 10 Ace
```

Dealer is usually stronger.

So your move changes depending on what dealer has.

Do not just look at your own cards.

Look at dealer card too.

---

# HARD HAND

Hard hand means no useful Ace being used as 11.

Examples:

```text
10 + 6 = 16
```

or:

```text
9 + 7 = 16
```

Very simple strategy used by this program:

```text
17 or more = Stand

13-16:
    Dealer 2-6 = Stand
    Dealer 7-Ace = Hit

12:
    Dealer 4-6 = Stand
    Otherwise = Hit

11:
    Double if possible

10:
    Double against dealer 2-9 if possible

9:
    Double against dealer 3-6 if possible

8 or less:
    Hit
```

This is the simplified strategy inside the program.

---

# SOFT HAND

Soft hand means you have an Ace that can be 11.

Example:

```text
Ace + 7
```

This can be:

```text
18
```

or:

```text
8
```

This is nice because the Ace can change to 1 if needed.

The tutor knows this.

---

# PAIRS

Some pairs should split.

The tutor uses rules like:

```text
Aces = Split

8s = Split

10s = Do NOT split

5s = Do NOT split

9s = Split in certain situations

7s = Split in certain situations

6s = Split in certain situations

4s = Split only in some situations

2s / 3s = Split in certain situations
```

You can open:

**Game → View Strategy Help**

to see the strategy list inside the game.

---

# MONEY

This game use fake money called chips.

Default starting money is:

```text
1000
```

Default bet is:

```text
25
```

So you start with:

```text
1000 chips
```

You bet:

```text
25
```

Then play Blackjack.

You can change starting money and default bet in Options.

---

# BLACKJACK

If your first two cards make 21:

```text
Ace + 10
```

or:

```text
Ace + Jack
```

or:

```text
Ace + Queen
```

or:

```text
Ace + King
```

that is Blackjack.

The normal Blackjack payout is:

```text
1.5
```

So a 25 chip Blackjack win gives 37.5 chips profit.

The payout can be changed in Options.

---

# GAME MENU

At top is:

**Game**

It have:

```text
New Game
New Round
Save Game
Load Game
View History
View Strategy Help
Quit
```

New Game reset everything.

New Round start another hand.

Save Game save the game.

Load Game load an old game.

View History show what happened.

Strategy Help show the dumbed-down strategy rules.

Quit close game.

---

# OPTIONS MENU

There is also:

**Options**

Here you can change stuff.

You can change:

```text
Coaching
Number of Decks
Dealer Hits Soft 17
Double After Split
Blackjack Payout
Starting Bankroll
Default Bet
Surrender
Insurance
```

Coaching is the tutor.

Turn it off if you want to play without the tutor yelling at you.

The settings are controlled from the Options menu.

---

# COACHING

If Coaching is ON:

The game tells you what basic strategy says.

Example:

```text
Tutor:

With Hard 16 against dealer 10,
recommended action is Hit.

Hard 16 is usually not enough
against a dealer 10.
```

So you can learn while playing.

At the end of the round you also get a teaching report.

It tells you what choices you made.

It tells you what basic strategy wanted.

It also gives a little lesson.

---

# GAME HISTORY

The game keeps history.

You can open:

**Game → View History**

It shows events from the game.

Example stuff:

```text
Round started
Cards dealt
You Hit
You Stand
Dealer hits
Dealer busts
You win
```

History also have time and round number.

---

# SAVE GAME

You can save your game.

The save is a JSON file.

Later you can use:

**Game → Load Game**

and get the game back.

It saves things like:

* Player money
* Cards
* Dealer cards
* Current round
* Settings
* History
* Game report
* Shoe cards

So it is not just saving your money.

It save the actual game state.

---

# DEBUG MODE

There is a **Debug** menu.

Normal player probably do not need this.

It is for testing.

Debug can do stuff like:

```text
Inspect Game State
Force Player Hand
Force Dealer Upcard
Force Dealer Hole Card
Shuffle Shoe
Set Bankroll
Force Round Resolution
Peek Shoe
```

This is useful if you want to test specific Blackjack situations.

For example:

You want to test:

```text
Player = 8 + 8
Dealer = 10
```

Instead of playing 500 hands hoping to get it, Debug can force the cards.

Debug menu is built into the program.

---

# IMPORTANT

This is a **teaching simulator**.

It is not a perfect casino copy.

The strategy advisor is a simplified basic strategy system.

The game settings assume things like:

```text
Multiple decks
Dealer normally stands on soft 17
Double on first two cards
Split pairs
Double after split
```

The exact settings can be changed.

---

# NO REAL MONEY

This program use fake chips.

You cannot win real money.

You cannot lose real money.

You can make your fake bankroll:

```text
1000
```

Then lose all of it.

Then you can start a new game.

So do not panic.

Your imaginary casino money is okay.

---

# IF YOU ARE VERY NEW

Do this:

1. Start the program.
2. Start New Round.
3. Look at your cards.
4. Look at dealer card.
5. Look at what Tutor says.
6. Pick Hit, Stand, Double, or Split.
7. Read why the tutor liked or hated your choice.
8. Keep playing.
9. Look at Teaching Report after the round.
10. Repeat until Blackjack brain happen.

You do not need understand everything at first.

Just play.

The computer explain stuff.

---

# FILE REQUIREMENTS

You need:

```text
Python 3.10+
```

The program says it uses standard Python library only.

Main file:

```text
Blackjack.py
```

Run:

```text
python Blackjack.py
```

That is basically it.

---

# HAVE FUN

Press buttons.

Get cards.

Make bad decisions.

Learn why bad.

Then make less bad decisions.

Eventually maybe make good decisions.

That is whole point.

**PLAY BLACKJACK.**

**LOSE FAKE MONEY.**

**LEARN.**
