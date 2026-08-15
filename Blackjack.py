"""
=============================================================================
BLACKJACK TEACHING SIMULATOR
=============================================================================
A standalone Blackjack desktop card-game tutor built with Tkinter.

Architecture:
  - BlackjackGameEngine      : pure game logic, no Tkinter calls
  - PlayingCard              : standard playing card model
  - BlackjackHand            : hand totals, soft/hard/pair/blackjack logic
  - ShoeManager              : multi-deck shoe and discard management
  - BlackjackStrategyAdvisor : simplified basic-strategy teaching engine
  - BlackjackApp             : Tkinter GUI/controller, logging, save/load, debug

Run with:  python blackjack_teaching_simulator.py
Requires:  Python 3.10+, standard library only
=============================================================================
"""

from __future__ import annotations

import json
import os
import random
import time
import webbrowser
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, scrolledtext, ttk


# =============================================================================
# LOCAL HELPERS
# =============================================================================


def _script_dir() -> str:
    """Return the folder containing this script."""
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


def _money(value: float) -> str:
    """Format play-money chip amounts cleanly."""
    if abs(value - round(value)) < 0.000001:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _safe_int(value: object, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    """Convert to int with bounds and fallback."""
    try:
        result = int(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(minimum, result)
    if maximum is not None:
        result = min(maximum, result)
    return result


# =============================================================================
# CARD / HAND MODELS
# =============================================================================


SUITS = ["spades", "hearts", "diamonds", "clubs"]
SUIT_SYMBOLS = {
    "spades": "♠",
    "hearts": "♥",
    "diamonds": "♦",
    "clubs": "♣",
}
SUIT_NAMES = {
    "spades": "Spades",
    "hearts": "Hearts",
    "diamonds": "Diamonds",
    "clubs": "Clubs",
}
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
RANK_NAMES = {
    "A": "Ace",
    "J": "Jack",
    "Q": "Queen",
    "K": "King",
}


@dataclass
class PlayingCard:
    """A standard playing card."""

    rank: str
    suit: str
    deck_index: int = 1
    card_id: str = ""

    def __post_init__(self):
        if not self.card_id:
            self.card_id = f"{self.deck_index}:{self.rank}:{self.suit}:{id(self)}"

    @property
    def blackjack_value(self) -> int:
        """Return this card's Blackjack point value, with Ace initially 11."""
        if self.rank == "A":
            return 11
        if self.rank in {"10", "J", "Q", "K"}:
            return 10
        return int(self.rank)

    @property
    def pair_value(self) -> str:
        """Return the pair identity used by basic strategy."""
        if self.rank in {"10", "J", "Q", "K"}:
            return "10"
        return self.rank

    @property
    def short_label(self) -> str:
        return f"{self.rank}{SUIT_SYMBOLS.get(self.suit, '?')}"

    @property
    def display(self) -> str:
        rank_name = RANK_NAMES.get(self.rank, self.rank)
        suit_name = SUIT_NAMES.get(self.suit, self.suit.title())
        return f"{rank_name} of {suit_name}"

    def to_dict(self) -> dict:
        return {
            "rank": self.rank,
            "suit": self.suit,
            "deck_index": self.deck_index,
            "card_id": self.card_id,
        }

    @staticmethod
    def from_dict(data: dict) -> "PlayingCard":
        return PlayingCard(
            rank=str(data.get("rank", "A")),
            suit=str(data.get("suit", "spades")),
            deck_index=_safe_int(data.get("deck_index", 1), 1, 1),
            card_id=str(data.get("card_id", "")),
        )


@dataclass
class StrategyDecision:
    """One recorded player decision and the tutor's basic-strategy judgment."""

    hand_number: int
    cards: list[str]
    total: int
    hand_type: str
    dealer_upcard: str
    dealer_value: int
    legal_actions: list[str]
    chosen_action: str
    recommended_action: str
    correct: bool
    explanation: str
    timestamp: float = field(default_factory=time.time)

    def summary(self) -> str:
        result = "Correct" if self.correct else "Mistake"
        cards = " ".join(self.cards)
        return (
            f"Hand {self.hand_number}: {self.hand_type} {self.total} ({cards}) "
            f"against dealer {self.dealer_upcard}. Chose {self.chosen_action}; "
            f"recommended {self.recommended_action}. Result: {result}. {self.explanation}"
        )

    def to_dict(self) -> dict:
        return {
            "hand_number": self.hand_number,
            "cards": self.cards,
            "total": self.total,
            "hand_type": self.hand_type,
            "dealer_upcard": self.dealer_upcard,
            "dealer_value": self.dealer_value,
            "legal_actions": self.legal_actions,
            "chosen_action": self.chosen_action,
            "recommended_action": self.recommended_action,
            "correct": self.correct,
            "explanation": self.explanation,
            "timestamp": self.timestamp,
        }

    @staticmethod
    def from_dict(data: dict) -> "StrategyDecision":
        return StrategyDecision(
            hand_number=_safe_int(data.get("hand_number", 1), 1, 1),
            cards=list(data.get("cards", [])),
            total=_safe_int(data.get("total", 0), 0),
            hand_type=str(data.get("hand_type", "Hard")),
            dealer_upcard=str(data.get("dealer_upcard", "?")),
            dealer_value=_safe_int(data.get("dealer_value", 0), 0),
            legal_actions=list(data.get("legal_actions", [])),
            chosen_action=str(data.get("chosen_action", "")),
            recommended_action=str(data.get("recommended_action", "")),
            correct=bool(data.get("correct", False)),
            explanation=str(data.get("explanation", "")),
            timestamp=float(data.get("timestamp", time.time())),
        )


@dataclass
class BlackjackHand:
    """A player or dealer Blackjack hand."""

    cards: list[PlayingCard] = field(default_factory=list)
    bet: float = 0.0
    doubled: bool = False
    from_split: bool = False
    complete: bool = False
    result: str = ""
    payout_returned: float = 0.0
    decisions: list[StrategyDecision] = field(default_factory=list)
    initial_cards: list[str] = field(default_factory=list)

    def add_card(self, card: PlayingCard):
        self.cards.append(card)
        if not self.initial_cards and len(self.cards) == 2:
            self.initial_cards = [c.short_label for c in self.cards]

    def card_labels(self) -> list[str]:
        return [card.short_label for card in self.cards]

    def display_cards(self) -> str:
        return " ".join(self.card_labels()) if self.cards else "(empty)"

    def raw_total(self) -> int:
        return sum(card.blackjack_value for card in self.cards)

    def best_total(self) -> int:
        total = self.raw_total()
        aces = sum(1 for card in self.cards if card.rank == "A")
        while total > 21 and aces:
            total -= 10
            aces -= 1
        return total

    def possible_totals(self) -> list[int]:
        totals = [sum(1 if c.rank == "A" else c.blackjack_value for c in self.cards)]
        aces = sum(1 for c in self.cards if c.rank == "A")
        for _ in range(aces):
            totals.append(totals[-1] + 10)
        return sorted(set(t for t in totals if t <= 31))

    def is_soft(self) -> bool:
        total = self.raw_total()
        aces = sum(1 for card in self.cards if card.rank == "A")
        while total > 21 and aces:
            total -= 10
            aces -= 1
        return aces > 0 and total <= 21

    def is_bust(self) -> bool:
        return self.best_total() > 21

    def is_blackjack(self) -> bool:
        return len(self.cards) == 2 and not self.from_split and self.best_total() == 21

    def is_pair(self) -> bool:
        return len(self.cards) == 2 and self.cards[0].pair_value == self.cards[1].pair_value

    def pair_value(self) -> str | None:
        if not self.is_pair():
            return None
        return self.cards[0].pair_value

    def hand_type(self) -> str:
        if self.is_pair():
            return "Pair"
        if self.is_soft():
            return "Soft"
        return "Hard"

    def summary_label(self) -> str:
        if not self.cards:
            return "Empty"
        if self.is_blackjack():
            return "Blackjack"
        if self.is_bust():
            return f"Bust ({self.best_total()})"
        return f"{self.hand_type()} {self.best_total()}"

    def to_dict(self) -> dict:
        return {
            "cards": [card.to_dict() for card in self.cards],
            "bet": self.bet,
            "doubled": self.doubled,
            "from_split": self.from_split,
            "complete": self.complete,
            "result": self.result,
            "payout_returned": self.payout_returned,
            "decisions": [decision.to_dict() for decision in self.decisions],
            "initial_cards": self.initial_cards,
        }

    @staticmethod
    def from_dict(data: dict) -> "BlackjackHand":
        hand = BlackjackHand(
            cards=[PlayingCard.from_dict(card) for card in data.get("cards", [])],
            bet=float(data.get("bet", 0.0)),
            doubled=bool(data.get("doubled", False)),
            from_split=bool(data.get("from_split", False)),
            complete=bool(data.get("complete", False)),
            result=str(data.get("result", "")),
            payout_returned=float(data.get("payout_returned", 0.0)),
            decisions=[StrategyDecision.from_dict(d) for d in data.get("decisions", [])],
            initial_cards=list(data.get("initial_cards", [])),
        )
        return hand


@dataclass
class BlackjackPlayer:
    """Single human player's bankroll and active hands."""

    name: str = "You"
    bankroll: float = 1000.0
    hands: list[BlackjackHand] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "bankroll": self.bankroll,
            "hands": [hand.to_dict() for hand in self.hands],
        }

    @staticmethod
    def from_dict(data: dict) -> "BlackjackPlayer":
        return BlackjackPlayer(
            name=str(data.get("name", "You")),
            bankroll=float(data.get("bankroll", 1000.0)),
            hands=[BlackjackHand.from_dict(hand) for hand in data.get("hands", [])],
        )


@dataclass
class GameEvent:
    """A chronological game event for history and save/load."""

    round_number: int
    description: str
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "round_number": self.round_number,
            "description": self.description,
            "timestamp": self.timestamp,
        }

    @staticmethod
    def from_dict(data: dict) -> "GameEvent":
        return GameEvent(
            round_number=_safe_int(data.get("round_number", 0), 0),
            description=str(data.get("description", "")),
            timestamp=float(data.get("timestamp", time.time())),
        )


# =============================================================================
# SHOE MANAGER
# =============================================================================


class ShoeManager:
    """Manage a multi-deck Blackjack shoe and discard tray."""

    def __init__(self, num_decks: int = 6, build: bool = True):
        self.num_decks = max(1, int(num_decks))
        self.cards: list[PlayingCard] = []
        self.discard: list[PlayingCard] = []
        if build:
            self.build_shoe()

    def build_shoe(self):
        cards: list[PlayingCard] = []
        for deck_index in range(1, self.num_decks + 1):
            for suit in SUITS:
                for rank in RANKS:
                    uid = f"{deck_index}:{rank}:{suit}:{random.randint(100000, 999999)}:{time.time_ns()}"
                    cards.append(PlayingCard(rank=rank, suit=suit, deck_index=deck_index, card_id=uid))
        random.shuffle(cards)
        self.cards = cards
        self.discard = []

    def shuffle(self):
        random.shuffle(self.cards)

    def cards_remaining(self) -> int:
        return len(self.cards)

    def draw(self) -> PlayingCard:
        if not self.cards:
            self.reshuffle_discards()
        if not self.cards:
            self.build_shoe()
        return self.cards.pop()

    def reshuffle_discards(self):
        if not self.discard:
            return
        self.cards.extend(self.discard)
        self.discard = []
        random.shuffle(self.cards)

    def discard_cards(self, cards: list[PlayingCard]):
        self.discard.extend(cards)

    def peek(self, count: int = 12) -> list[PlayingCard]:
        return self.cards[-min(count, len(self.cards)):][::-1]

    def to_dict(self) -> dict:
        return {
            "num_decks": self.num_decks,
            "cards": [card.to_dict() for card in self.cards],
            "discard": [card.to_dict() for card in self.discard],
        }

    @staticmethod
    def from_dict(data: dict) -> "ShoeManager":
        shoe = ShoeManager(num_decks=_safe_int(data.get("num_decks", 6), 6, 1), build=False)
        shoe.cards = [PlayingCard.from_dict(card) for card in data.get("cards", [])]
        shoe.discard = [PlayingCard.from_dict(card) for card in data.get("discard", [])]
        if not shoe.cards and not shoe.discard:
            shoe.build_shoe()
        return shoe


# =============================================================================
# STRATEGY ADVISOR
# =============================================================================


class BlackjackStrategyAdvisor:
    """Simplified Blackjack basic-strategy tutor.

    The table assumes multi-deck Blackjack, dealer stands on soft 17 by default,
    double on any first two cards, split pairs, and double after split.
    """

    ACTION_HIT = "Hit"
    ACTION_STAND = "Stand"
    ACTION_DOUBLE = "Double"
    ACTION_SPLIT = "Split"

    def recommend(
        self,
        hand: BlackjackHand,
        dealer_upcard: PlayingCard,
        legal_actions: list[str],
        double_after_split: bool = True,
    ) -> tuple[str, str]:
        """Return (recommended_action, beginner-friendly explanation)."""
        legal = set(legal_actions)
        dealer_value = self._dealer_value(dealer_upcard)
        dealer_label = self._dealer_label(dealer_upcard)

        if not hand.cards:
            return self.ACTION_HIT, "No player cards are visible yet."

        if hand.is_blackjack():
            return self.ACTION_STAND, "You already have a natural Blackjack. There is nothing to improve."

        pair = hand.pair_value()
        if pair and self.ACTION_SPLIT in legal:
            split_action, split_reason = self._pair_strategy(pair, dealer_value, double_after_split)
            if split_action == self.ACTION_SPLIT:
                return self.ACTION_SPLIT, split_reason
            if split_action == self.ACTION_STAND:
                return self.ACTION_STAND, split_reason
            # Pair of 5s is treated as hard 10; some pair rules intentionally fall through.

        if hand.is_soft():
            action, explanation = self._soft_strategy(hand.best_total(), dealer_value, dealer_label, self.ACTION_DOUBLE in legal)
        else:
            action, explanation = self._hard_strategy(hand.best_total(), dealer_value, dealer_label, self.ACTION_DOUBLE in legal)

        if action == self.ACTION_DOUBLE and self.ACTION_DOUBLE not in legal:
            return self.ACTION_HIT, explanation + " Doubling is not legal now, so the next-best play is to hit."
        if action not in legal:
            # In rare debug-created states, fall back safely.
            if self.ACTION_STAND in legal and hand.best_total() >= 17:
                return self.ACTION_STAND, "This unusual hand is best handled by standing because the total is already strong."
            return self.ACTION_HIT, "This unusual hand is best handled by taking another card."
        return action, explanation

    def decision_record(
        self,
        hand_number: int,
        hand: BlackjackHand,
        dealer_upcard: PlayingCard,
        legal_actions: list[str],
        chosen_action: str,
        double_after_split: bool = True,
    ) -> StrategyDecision:
        recommended, explanation = self.recommend(hand, dealer_upcard, legal_actions, double_after_split)
        total = hand.best_total()
        hand_type = hand.hand_type()
        correct = chosen_action == recommended
        if correct:
            explanation = "You did the right thing. " + explanation
        else:
            explanation = f"Basic strategy preferred {recommended}. " + explanation
        return StrategyDecision(
            hand_number=hand_number,
            cards=hand.card_labels(),
            total=total,
            hand_type=hand_type,
            dealer_upcard=dealer_upcard.short_label,
            dealer_value=self._dealer_value(dealer_upcard),
            legal_actions=legal_actions,
            chosen_action=chosen_action,
            recommended_action=recommended,
            correct=correct,
            explanation=explanation,
        )

    @staticmethod
    def _dealer_value(card: PlayingCard) -> int:
        return 11 if card.rank == "A" else card.blackjack_value

    @staticmethod
    def _dealer_label(card: PlayingCard) -> str:
        return "Ace" if card.rank == "A" else str(card.blackjack_value)

    def _hard_strategy(self, total: int, dealer: int, dealer_label: str, can_double: bool) -> tuple[str, str]:
        if total >= 17:
            return self.ACTION_STAND, f"Hard {total} is already strong, so standing avoids unnecessary bust risk."
        if 13 <= total <= 16:
            if 2 <= dealer <= 6:
                return self.ACTION_STAND, (
                    f"Hard {total} is weak, but the dealer's {dealer_label} is also weak. "
                    "Standing lets the dealer take the bust risk."
                )
            return self.ACTION_HIT, (
                f"Hard {total} is usually not enough against a dealer {dealer_label}. "
                "Standing loses too often, so hitting is the better long-term play even though busting is possible."
            )
        if total == 12:
            if 4 <= dealer <= 6:
                return self.ACTION_STAND, (
                    "Hard 12 is fragile, but dealer 4 through 6 are weak upcards. "
                    "Standing is correct because the dealer has a meaningful bust chance."
                )
            return self.ACTION_HIT, (
                f"Hard 12 is not strong enough against dealer {dealer_label}. "
                "A small card helps you, and standing gives the dealer too easy a path to beat you."
            )
        if total == 11:
            if can_double:
                return self.ACTION_DOUBLE, (
                    "Hard 11 is one of the best doubling hands because many next cards make 19, 20, or 21. "
                    "Doubling gets more chips out when your edge is good."
                )
            return self.ACTION_HIT, "Hard 11 wants another card. Doubling would be ideal, but hitting is correct when double is unavailable."
        if total == 10:
            if 2 <= dealer <= 9 and can_double:
                return self.ACTION_DOUBLE, (
                    f"Hard 10 is strong against dealer {dealer_label}. "
                    "Doubling is recommended because a 10-value card gives you 20."
                )
            return self.ACTION_HIT, (
                f"Hard 10 should take another card. Against dealer {dealer_label}, doubling is not preferred or not available."
            )
        if total == 9:
            if 3 <= dealer <= 6 and can_double:
                return self.ACTION_DOUBLE, (
                    f"Hard 9 is a good attacking hand against dealer {dealer_label}, a weak upcard. "
                    "Doubling is the higher-value play."
                )
            return self.ACTION_HIT, "Hard 9 is not enough to stand. Take another card."
        return self.ACTION_HIT, f"Hard {total} is too low to stand. Hit and build a stronger hand."

    def _soft_strategy(self, total: int, dealer: int, dealer_label: str, can_double: bool) -> tuple[str, str]:
        if total >= 20:
            return self.ACTION_STAND, f"Soft {total} is already excellent. Standing protects a strong hand."
        if total == 19:
            if dealer == 6 and can_double:
                return self.ACTION_DOUBLE, (
                    "Soft 19 is already strong, and dealer 6 is weak. "
                    "Doubling is an aggressive but profitable basic-strategy play here."
                )
            return self.ACTION_STAND, "Soft 19 is strong enough to stand against almost everything."
        if total == 18:
            if 3 <= dealer <= 6 and can_double:
                return self.ACTION_DOUBLE, (
                    f"Soft 18 has upside against dealer {dealer_label}. "
                    "Because the Ace can count as 1, one hit cannot bust you, and doubling pressures a weak dealer card."
                )
            if dealer in {2, 7, 8}:
                return self.ACTION_STAND, (
                    f"Soft 18 is strong enough against dealer {dealer_label}. "
                    "Standing keeps a decent made hand."
                )
            return self.ACTION_HIT, (
                f"Soft 18 is not strong enough against dealer {dealer_label}. "
                "The Ace protects you from busting on one hit, so try to improve."
            )
        if total == 17:
            if 3 <= dealer <= 6 and can_double:
                return self.ACTION_DOUBLE, (
                    f"Soft 17 should attack dealer {dealer_label}. "
                    "The dealer is weak and your Ace gives you flexibility."
                )
            return self.ACTION_HIT, "Soft 17 is not a made hand. Hit because one card cannot bust you."
        if total in {15, 16}:
            if 4 <= dealer <= 6 and can_double:
                return self.ACTION_DOUBLE, (
                    f"Soft {total} is a good double against dealer {dealer_label}. "
                    "The dealer's upcard is weak and your Ace keeps the hand flexible."
                )
            return self.ACTION_HIT, f"Soft {total} needs improvement. Hit because the Ace can drop to 1 if needed."
        if total in {13, 14}:
            if 5 <= dealer <= 6 and can_double:
                return self.ACTION_DOUBLE, (
                    f"Soft {total} can double against dealer {dealer_label}. "
                    "This is a favorable spot because the dealer is more likely to break."
                )
            return self.ACTION_HIT, f"Soft {total} is low. Hit; your Ace makes the hand safe to improve."
        return self.ACTION_HIT, f"Soft {total} is too low to stand. Hit and use the Ace flexibility."

    def _pair_strategy(self, pair: str, dealer: int, double_after_split: bool) -> tuple[str, str]:
        if pair == "A":
            return self.ACTION_SPLIT, "Always split Aces. Two starting 11s are much stronger as separate hands."
        if pair == "8":
            return self.ACTION_SPLIT, "Always split 8s. Hard 16 is miserable, but two 8s give you two chances to build decent hands."
        if pair == "10":
            return self.ACTION_STAND, "Never split 10-value pairs. A total of 20 is already one of the best hands in Blackjack."
        if pair == "5":
            return self.ACTION_HIT, "Never split 5s. Treat them as hard 10, which is a strong drawing or doubling hand."
        if pair == "9":
            if dealer in {2, 3, 4, 5, 6, 8, 9}:
                return self.ACTION_SPLIT, "Split 9s against dealer 2-6, 8, or 9 to build two strong hands."
            return self.ACTION_STAND, "Do not split 9s against dealer 7, 10, or Ace. Hard 18 is better kept together."
        if pair == "7":
            if 2 <= dealer <= 7:
                return self.ACTION_SPLIT, "Split 7s against dealer 2 through 7 because the dealer is vulnerable enough."
            return self.ACTION_HIT, "Do not split 7s against strong dealer cards. Hit instead."
        if pair == "6":
            if 2 <= dealer <= 6:
                return self.ACTION_SPLIT, "Split 6s against dealer 2 through 6 because the dealer can bust often enough."
            return self.ACTION_HIT, "Do not split 6s against strong dealer cards. Hit instead."
        if pair == "4":
            if dealer in {5, 6} and double_after_split:
                return self.ACTION_SPLIT, "Split 4s only against dealer 5 or 6 when double-after-split is allowed."
            return self.ACTION_HIT, "Do not split 4s here. Hit and try to improve the low total."
        if pair in {"2", "3"}:
            if 2 <= dealer <= 7:
                return self.ACTION_SPLIT, "Split 2s and 3s against dealer 2 through 7 to turn one weak hand into two playable starts."
            return self.ACTION_HIT, "Do not split this low pair against a strong dealer card. Hit instead."
        return self.ACTION_HIT, "This pair is best treated as a normal hand."


# =============================================================================
# GAME ENGINE
# =============================================================================


DEFAULT_SETTINGS = {
    "num_decks": 6,
    "dealer_hits_soft_17": False,
    "blackjack_payout": 1.5,
    "starting_bankroll": 1000,
    "default_bet": 25,
    "surrender_enabled": False,
    "insurance_enabled": False,
    "max_splits": 3,
    "double_after_split": True,
    "coaching_enabled": True,
}

PHASE_IDLE = "idle"
PHASE_PLAYER = "player_turn"
PHASE_DEALER = "dealer_turn"
PHASE_ROUND_OVER = "round_over"


class BlackjackGameEngine:
    """Pure Blackjack game engine. This class contains no Tkinter code."""

    def __init__(self, settings: dict | None = None):
        self.settings = {**DEFAULT_SETTINGS, **(settings or {})}
        self.settings["num_decks"] = _safe_int(self.settings.get("num_decks", 6), 6, 1, 12)
        self.settings["max_splits"] = _safe_int(self.settings.get("max_splits", 3), 3, 0, 3)
        self.player = BlackjackPlayer(bankroll=float(self.settings.get("starting_bankroll", 1000)))
        self.dealer_hand = BlackjackHand()
        self.shoe = ShoeManager(num_decks=int(self.settings["num_decks"]))
        self.advisor = BlackjackStrategyAdvisor()
        self.round_number = 0
        self.active_hand_index = 0
        self.phase = PHASE_IDLE
        self.current_bet = float(self.settings.get("default_bet", 25))
        self.split_count = 0
        self.round_start_bankroll = self.player.bankroll
        self.round_report = ""
        self.history: list[GameEvent] = []
        self.pending_messages: list[str] = []
        self.dealer_hole_revealed = False

    # ------------------------------------------------------------------
    # Round lifecycle
    # ------------------------------------------------------------------

    def start_new_game(self):
        """Reset bankroll, shoe, history, and start from idle."""
        self.player = BlackjackPlayer(bankroll=float(self.settings.get("starting_bankroll", 1000)))
        self.dealer_hand = BlackjackHand()
        self.shoe = ShoeManager(num_decks=int(self.settings.get("num_decks", 6)))
        self.round_number = 0
        self.active_hand_index = 0
        self.phase = PHASE_IDLE
        self.current_bet = float(self.settings.get("default_bet", 25))
        self.split_count = 0
        self.round_report = ""
        self.history = []
        self.pending_messages = []
        self.dealer_hole_revealed = False
        self._record("New game started.")

    def start_round(self, bet: float | int | str | None = None) -> tuple[bool, list[str]]:
        """Start a new Blackjack round with a validated bet."""
        if self.phase not in {PHASE_IDLE, PHASE_ROUND_OVER}:
            return False, ["Finish the current round before starting another one."]

        try:
            wager = float(self.current_bet if bet is None else bet)
        except (TypeError, ValueError):
            return False, ["Bet must be a number."]
        if wager <= 0:
            return False, ["Bet must be greater than 0."]
        if wager > self.player.bankroll:
            return False, [f"Bet is too high. Bankroll is {_money(self.player.bankroll)} chips."]

        self._discard_round_cards()
        if self.shoe.cards_remaining() < 40:
            self.shoe.reshuffle_discards()
            if self.shoe.cards_remaining() < 40:
                self.shoe.build_shoe()

        self.round_number += 1
        self.current_bet = wager
        self.round_start_bankroll = self.player.bankroll
        self.player.bankroll -= wager
        self.player.hands = [BlackjackHand(bet=wager)]
        self.dealer_hand = BlackjackHand()
        self.active_hand_index = 0
        self.split_count = 0
        self.round_report = ""
        self.dealer_hole_revealed = False
        self.phase = PHASE_PLAYER

        # Initial deal: player, dealer up, player, dealer hole.
        self.player.hands[0].add_card(self.shoe.draw())
        self.dealer_hand.add_card(self.shoe.draw())
        self.player.hands[0].add_card(self.shoe.draw())
        self.dealer_hand.add_card(self.shoe.draw())

        msgs = [
            "",
            "═" * 58,
            f"ROUND {self.round_number} STARTED",
            f"Bet: {_money(wager)} | Bankroll after bet: {_money(self.player.bankroll)}",
            f"Your hand: {self.player.hands[0].display_cards()} ({self.player.hands[0].summary_label()})",
            f"Dealer shows: {self.dealer_upcard().short_label}",
        ]
        for msg in msgs:
            self._record(msg)

        player_blackjack = self.player.hands[0].is_blackjack()
        dealer_blackjack = self.dealer_hand.is_blackjack()

        # Dealer peeks for Blackjack when showing Ace or 10-value card.
        if self.dealer_upcard().blackjack_value in {10, 11}:
            self._record("Dealer peeks for Blackjack.")
            msgs.append("Dealer peeks for Blackjack.")

        if player_blackjack or dealer_blackjack:
            self.dealer_hole_revealed = True
            msgs.append(f"Dealer hole card revealed: {self.dealer_hand.cards[1].short_label}")
            self._resolve_round(dealer_already_played=True)
            msgs.extend(self.pending_messages)
            self.pending_messages.clear()
            return True, msgs

        recommendation = self.current_recommendation_text()
        if recommendation:
            msgs.append(recommendation)
        return True, msgs

    def _discard_round_cards(self):
        cards: list[PlayingCard] = []
        for hand in self.player.hands:
            cards.extend(hand.cards)
        cards.extend(self.dealer_hand.cards)
        if cards:
            self.shoe.discard_cards(cards)

    # ------------------------------------------------------------------
    # State helpers
    # ------------------------------------------------------------------

    def dealer_upcard(self) -> PlayingCard:
        if not self.dealer_hand.cards:
            return PlayingCard("A", "spades")
        return self.dealer_hand.cards[0]

    def active_hand(self) -> BlackjackHand | None:
        if not self.player.hands:
            return None
        if self.active_hand_index >= len(self.player.hands):
            return None
        return self.player.hands[self.active_hand_index]

    def legal_actions(self, hand: BlackjackHand | None = None) -> list[str]:
        if self.phase != PHASE_PLAYER:
            return []
        hand = hand or self.active_hand()
        if hand is None or hand.complete or hand.is_bust() or hand.is_blackjack():
            return []
        actions = [BlackjackStrategyAdvisor.ACTION_HIT, BlackjackStrategyAdvisor.ACTION_STAND]
        if len(hand.cards) == 2 and not hand.doubled and self.player.bankroll >= hand.bet:
            if not hand.from_split or self.settings.get("double_after_split", True):
                actions.append(BlackjackStrategyAdvisor.ACTION_DOUBLE)
        if (
            hand.is_pair()
            and len(hand.cards) == 2
            and self.split_count < int(self.settings.get("max_splits", 3))
            and self.player.bankroll >= hand.bet
        ):
            actions.append(BlackjackStrategyAdvisor.ACTION_SPLIT)
        return actions

    def current_recommendation(self) -> tuple[str, str] | None:
        hand = self.active_hand()
        if hand is None or self.phase != PHASE_PLAYER:
            return None
        legal = self.legal_actions(hand)
        if not legal:
            return None
        return self.advisor.recommend(
            hand,
            self.dealer_upcard(),
            legal,
            double_after_split=bool(self.settings.get("double_after_split", True)),
        )

    def coaching_enabled(self) -> bool:
        return bool(self.settings.get("coaching_enabled", True))

    def current_recommendation_text(self) -> str:
        if not self.coaching_enabled():
            return ""
        rec = self.current_recommendation()
        hand = self.active_hand()
        if rec is None or hand is None:
            return ""
        action, reason = rec
        return (
            f"Tutor: With {hand.summary_label()} ({hand.display_cards()}) against dealer "
            f"{self.dealer_upcard().short_label}, recommended action is {action}. {reason}"
        )

    # ------------------------------------------------------------------
    # Player actions
    # ------------------------------------------------------------------

    def player_action(self, action: str) -> tuple[bool, list[str]]:
        """Execute Hit, Stand, Double, or Split for the active hand."""
        if self.phase != PHASE_PLAYER:
            return False, ["No player action is available right now."]
        hand = self.active_hand()
        if hand is None:
            return False, ["No active hand is available."]
        legal = self.legal_actions(hand)
        if action not in legal:
            return False, [self._illegal_action_reason(action, hand, legal)]

        if self.coaching_enabled():
            decision = self.advisor.decision_record(
                hand_number=self.active_hand_index + 1,
                hand=hand,
                dealer_upcard=self.dealer_upcard(),
                legal_actions=legal,
                chosen_action=action,
                double_after_split=bool(self.settings.get("double_after_split", True)),
            )
            hand.decisions.append(decision)
            msgs = [decision.summary()]
            self._record(decision.summary())
        else:
            plain = (
                f"Hand {self.active_hand_index + 1}: {hand.summary_label()} "
                f"({hand.display_cards()}) vs dealer {self.dealer_upcard().short_label}. Chose {action}."
            )
            msgs = [plain]
            self._record(plain)

        if action == BlackjackStrategyAdvisor.ACTION_HIT:
            card = self.shoe.draw()
            hand.add_card(card)
            msgs.append(f"You hit and draw {card.short_label}.")
            self._record(msgs[-1])
            if hand.is_bust():
                hand.complete = True
                msgs.append(f"Hand {self.active_hand_index + 1} busts with {hand.best_total()}.")
                self._record(msgs[-1])
                self._advance_or_dealer()
            elif hand.best_total() == 21:
                hand.complete = True
                msgs.append(f"Hand {self.active_hand_index + 1} reaches 21 and stands automatically.")
                self._record(msgs[-1])
                self._advance_or_dealer()
            else:
                rec = self.current_recommendation_text()
                if rec:
                    msgs.append(rec)

        elif action == BlackjackStrategyAdvisor.ACTION_STAND:
            hand.complete = True
            msgs.append(f"You stand on Hand {self.active_hand_index + 1} with {hand.summary_label()}.")
            self._record(msgs[-1])
            self._advance_or_dealer()

        elif action == BlackjackStrategyAdvisor.ACTION_DOUBLE:
            self.player.bankroll -= hand.bet
            hand.bet *= 2
            hand.doubled = True
            card = self.shoe.draw()
            hand.add_card(card)
            hand.complete = True
            msgs.append(f"You double down to {_money(hand.bet)} chips and draw one card: {card.short_label}.")
            if hand.is_bust():
                msgs.append(f"Hand {self.active_hand_index + 1} busts with {hand.best_total()}.")
            else:
                msgs.append(f"Hand {self.active_hand_index + 1} is complete at {hand.summary_label()}.")
            for msg in msgs[-2:]:
                self._record(msg)
            self._advance_or_dealer()

        elif action == BlackjackStrategyAdvisor.ACTION_SPLIT:
            ok, split_msgs = self._split_active_hand()
            msgs.extend(split_msgs)
            if not ok:
                return False, msgs
            rec = self.current_recommendation_text()
            if rec:
                msgs.append(rec)

        if self.phase == PHASE_DEALER:
            dealer_msgs = self._play_dealer_and_resolve()
            msgs.extend(dealer_msgs)
        elif self.phase == PHASE_ROUND_OVER:
            msgs.extend(self.pending_messages)
            self.pending_messages.clear()
        return True, msgs

    def _illegal_action_reason(self, action: str, hand: BlackjackHand, legal: list[str]) -> str:
        if action == BlackjackStrategyAdvisor.ACTION_DOUBLE:
            if len(hand.cards) != 2:
                return "Double down is only allowed as the first decision on a two-card hand."
            if self.player.bankroll < hand.bet:
                return "You do not have enough bankroll to double down."
            if hand.from_split and not self.settings.get("double_after_split", True):
                return "Double after split is disabled in the current settings."
        if action == BlackjackStrategyAdvisor.ACTION_SPLIT:
            if not hand.is_pair():
                return "Split is only allowed when the two cards are a pair, including two 10-value cards."
            if self.player.bankroll < hand.bet:
                return "You do not have enough bankroll to split."
            if self.split_count >= int(self.settings.get("max_splits", 3)):
                return "Maximum split count has already been reached."
        if not legal:
            return "This hand has no legal actions right now."
        return f"{action} is not legal now. Legal actions: {', '.join(legal)}."

    def _split_active_hand(self) -> tuple[bool, list[str]]:
        hand = self.active_hand()
        if hand is None or not hand.is_pair() or len(hand.cards) != 2:
            return False, ["This hand cannot be split."]
        if self.player.bankroll < hand.bet:
            return False, ["You do not have enough bankroll to split."]

        second_card = hand.cards.pop()
        first_hand = BlackjackHand(cards=[hand.cards[0]], bet=hand.bet, from_split=True)
        second_hand = BlackjackHand(cards=[second_card], bet=hand.bet, from_split=True)
        self.player.bankroll -= hand.bet
        self.split_count += 1

        first_hand.add_card(self.shoe.draw())
        second_hand.add_card(self.shoe.draw())
        self.player.hands[self.active_hand_index] = first_hand
        self.player.hands.insert(self.active_hand_index + 1, second_hand)

        msgs = [
            f"You split into Hand {self.active_hand_index + 1}: {first_hand.display_cards()} "
            f"and Hand {self.active_hand_index + 2}: {second_hand.display_cards()}.",
            f"An extra {_money(second_hand.bet)} chip bet was placed. Bankroll: {_money(self.player.bankroll)}.",
        ]
        for msg in msgs:
            self._record(msg)
        return True, msgs

    def _advance_or_dealer(self):
        for idx in range(self.active_hand_index + 1, len(self.player.hands)):
            hand = self.player.hands[idx]
            if not hand.complete and not hand.is_bust():
                self.active_hand_index = idx
                return
        for idx, hand in enumerate(self.player.hands):
            if not hand.complete and not hand.is_bust():
                self.active_hand_index = idx
                return
        self.phase = PHASE_DEALER

    # ------------------------------------------------------------------
    # Dealer and resolution
    # ------------------------------------------------------------------

    def _play_dealer_and_resolve(self) -> list[str]:
        msgs: list[str] = []
        self.dealer_hole_revealed = True
        msgs.append(f"Dealer reveals hole card: {self.dealer_hand.cards[1].short_label}.")
        self._record(msgs[-1])

        if all(hand.is_bust() for hand in self.player.hands):
            msgs.append("All player hands busted, so the dealer does not draw.")
            self._record(msgs[-1])
            self._resolve_round(dealer_already_played=True)
            msgs.extend(self.pending_messages)
            self.pending_messages.clear()
            return msgs

        while self._dealer_should_hit():
            card = self.shoe.draw()
            self.dealer_hand.add_card(card)
            msgs.append(f"Dealer hits and draws {card.short_label}. Dealer now has {self.dealer_hand.summary_label()}.")
            self._record(msgs[-1])

        if self.dealer_hand.is_bust():
            msgs.append(f"Dealer busts with {self.dealer_hand.best_total()}.")
        else:
            soft_note = " soft" if self.dealer_hand.is_soft() else ""
            msgs.append(f"Dealer stands on{soft_note} {self.dealer_hand.best_total()}.")
        self._record(msgs[-1])

        self._resolve_round(dealer_already_played=True)
        msgs.extend(self.pending_messages)
        self.pending_messages.clear()
        return msgs

    def _dealer_should_hit(self) -> bool:
        total = self.dealer_hand.best_total()
        if total < 17:
            return True
        if total == 17 and self.dealer_hand.is_soft() and self.settings.get("dealer_hits_soft_17", False):
            return True
        return False

    def _resolve_round(self, dealer_already_played: bool = False):
        self.phase = PHASE_ROUND_OVER
        dealer_total = self.dealer_hand.best_total()
        dealer_bust = self.dealer_hand.is_bust()
        dealer_blackjack = self.dealer_hand.is_blackjack()
        blackjack_payout = float(self.settings.get("blackjack_payout", 1.5))
        msgs: list[str] = []

        for idx, hand in enumerate(self.player.hands, start=1):
            payout = 0.0
            if hand.is_bust():
                hand.result = f"Hand {idx}: Bust - lose {_money(hand.bet)}"
            elif hand.is_blackjack() and dealer_blackjack:
                payout = hand.bet
                hand.result = f"Hand {idx}: Blackjack push"
            elif hand.is_blackjack():
                payout = hand.bet + hand.bet * blackjack_payout
                hand.result = f"Hand {idx}: Blackjack wins {_money(hand.bet * blackjack_payout)} profit"
            elif dealer_blackjack:
                hand.result = f"Hand {idx}: Dealer Blackjack - lose {_money(hand.bet)}"
            elif dealer_bust:
                payout = hand.bet * 2
                hand.result = f"Hand {idx}: Dealer busts - win {_money(hand.bet)} profit"
            elif hand.best_total() > dealer_total:
                payout = hand.bet * 2
                hand.result = f"Hand {idx}: Win {_money(hand.bet)} profit"
            elif hand.best_total() == dealer_total:
                payout = hand.bet
                hand.result = f"Hand {idx}: Push - bet returned"
            else:
                hand.result = f"Hand {idx}: Lose {_money(hand.bet)}"
            hand.payout_returned = payout
            self.player.bankroll += payout
            msgs.append(hand.result)
            self._record(hand.result)

        net = self.player.bankroll - self.round_start_bankroll
        msgs.append(f"Net chip change this round: {_money(net)}. Bankroll: {_money(self.player.bankroll)}.")
        self._record(msgs[-1])
        self.round_report = self._build_round_report(net)
        report_label = "Teaching report" if self.coaching_enabled() else "Round summary"
        msgs.append(f"{report_label} created.")
        msgs.append(self.round_report)
        self._record(f"{report_label}:\n" + self.round_report)
        self.pending_messages.extend(msgs)

    def _build_round_report(self, net: float) -> str:
        coaching = self.coaching_enabled()
        lines: list[str] = []
        dealer_up = self.dealer_hand.cards[0].short_label if self.dealer_hand.cards else "?"
        initial = self.player.hands[0].initial_cards or self.player.hands[0].card_labels()[:2]
        lines.append(f"Round {self.round_number} " + ("Teaching Report" if coaching else "Summary"))
        lines.append("-" * 40)
        lines.append(f"Initial player hand: {' '.join(initial) if initial else '(unknown)'}")
        lines.append(f"Dealer upcard: {dealer_up}")
        lines.append("")

        all_decisions = [decision for hand in self.player.hands for decision in hand.decisions]
        if coaching:
            if all_decisions:
                lines.append("Decisions:")
                for decision in all_decisions:
                    verdict = "Right" if decision.correct else "Improve"
                    lines.append(
                        f"  Hand {decision.hand_number}: You had {decision.hand_type} {decision.total} "
                        f"against dealer {decision.dealer_upcard}. You chose {decision.chosen_action}; "
                        f"basic strategy says {decision.recommended_action}. {verdict}."
                    )
                    lines.append(f"    Why: {decision.explanation}")
            else:
                lines.append("Decisions: No player decision was needed because Blackjack resolved the hand immediately.")
            lines.append("")

        dealer_cards = self.dealer_hand.display_cards()
        hidden_note = "" if self.dealer_hole_revealed else " (hole card still hidden)"
        lines.append(f"Final dealer hand: {dealer_cards} — {self.dealer_hand.summary_label()}{hidden_note}")
        lines.append("Results:")
        for idx, hand in enumerate(self.player.hands, start=1):
            lines.append(f"  Hand {idx}: {hand.display_cards()} — {hand.summary_label()} — {hand.result}")
        lines.append(f"Net chip change: {_money(net)}")
        if coaching:
            lines.append("")
            lines.append("Lesson: " + self._round_lesson(all_decisions))
        return "\n".join(lines)

    def _round_lesson(self, decisions: list[StrategyDecision]) -> str:
        if not decisions:
            if self.player.hands and self.player.hands[0].is_blackjack():
                return "Natural Blackjack is automatic. The main lesson is to recognize that split hands do not count as natural Blackjacks later."
            return "The round ended before a meaningful decision. Watch the dealer upcard because it drives almost every Blackjack choice."
        mistakes = [d for d in decisions if not d.correct]
        if not mistakes:
            first = decisions[0]
            if 2 <= first.dealer_value <= 6:
                return (
                    f"You followed basic strategy. The dealer showed {first.dealer_upcard}, a weaker upcard, "
                    "so many hands should stand or double instead of taking unnecessary bust risk."
                )
            return (
                "You followed basic strategy. Against stronger dealer cards, it is often correct to hit weaker totals "
                "because standing lets the dealer beat you too easily."
            )
        first = mistakes[0]
        return (
            f"Focus on {first.hand_type} {first.total} against dealer {first.dealer_upcard}. "
            f"Basic strategy wanted {first.recommended_action}, not {first.chosen_action}. "
            "The best Blackjack decisions are based on your total plus the dealer's upcard, not on fear of the next card."
        )

    # ------------------------------------------------------------------
    # Debug / force helpers
    # ------------------------------------------------------------------

    def force_active_player_hand(self, cards: list[PlayingCard]) -> str:
        if not self.player.hands:
            self.player.hands = [BlackjackHand(bet=self.current_bet)]
            self.active_hand_index = 0
        hand = self.active_hand()
        assert hand is not None
        self.shoe.discard_cards(hand.cards)
        hand.cards = cards
        hand.complete = False
        hand.result = ""
        hand.decisions = []
        hand.initial_cards = [c.short_label for c in cards[:2]] if len(cards) >= 2 else []
        self.phase = PHASE_PLAYER
        self._record(f"DEBUG: Forced active player hand to {hand.display_cards()}.")
        return f"Forced active player hand to {hand.display_cards()}."

    def force_dealer_upcard(self, card: PlayingCard) -> str:
        if not self.dealer_hand.cards:
            self.dealer_hand.cards = [card, self.shoe.draw()]
        else:
            old = self.dealer_hand.cards[0]
            self.shoe.discard_cards([old])
            self.dealer_hand.cards[0] = card
        self._record(f"DEBUG: Forced dealer upcard to {card.short_label}.")
        return f"Forced dealer upcard to {card.short_label}."

    def force_dealer_hole_card(self, card: PlayingCard) -> str:
        while len(self.dealer_hand.cards) < 1:
            self.dealer_hand.cards.append(self.shoe.draw())
        if len(self.dealer_hand.cards) == 1:
            self.dealer_hand.cards.append(card)
        else:
            old = self.dealer_hand.cards[1]
            self.shoe.discard_cards([old])
            self.dealer_hand.cards[1] = card
        self._record(f"DEBUG: Forced dealer hole card to {card.short_label}.")
        return f"Forced dealer hole card to {card.short_label}."

    def force_round_resolution(self) -> list[str]:
        if self.phase not in {PHASE_PLAYER, PHASE_DEALER}:
            return ["No active round to resolve."]
        for hand in self.player.hands:
            hand.complete = True
        self.phase = PHASE_DEALER
        return self._play_dealer_and_resolve()

    def set_bankroll(self, amount: float) -> str:
        self.player.bankroll = max(0.0, float(amount))
        self._record(f"DEBUG: Bankroll set to {_money(self.player.bankroll)}.")
        return f"Bankroll set to {_money(self.player.bankroll)}."

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "settings": self.settings,
            "player": self.player.to_dict(),
            "dealer_hand": self.dealer_hand.to_dict(),
            "shoe": self.shoe.to_dict(),
            "round_number": self.round_number,
            "active_hand_index": self.active_hand_index,
            "phase": self.phase,
            "current_bet": self.current_bet,
            "split_count": self.split_count,
            "round_start_bankroll": self.round_start_bankroll,
            "round_report": self.round_report,
            "dealer_hole_revealed": self.dealer_hole_revealed,
            "history": [event.to_dict() for event in self.history],
        }

    @staticmethod
    def from_dict(data: dict) -> "BlackjackGameEngine":
        engine = BlackjackGameEngine(settings={**DEFAULT_SETTINGS, **data.get("settings", {})})
        engine.player = BlackjackPlayer.from_dict(data.get("player", {}))
        engine.dealer_hand = BlackjackHand.from_dict(data.get("dealer_hand", {}))
        engine.shoe = ShoeManager.from_dict(data.get("shoe", {"num_decks": engine.settings.get("num_decks", 6)}))
        engine.round_number = _safe_int(data.get("round_number", 0), 0)
        engine.active_hand_index = _safe_int(data.get("active_hand_index", 0), 0)
        engine.phase = str(data.get("phase", PHASE_IDLE))
        if engine.phase not in {PHASE_IDLE, PHASE_PLAYER, PHASE_DEALER, PHASE_ROUND_OVER}:
            engine.phase = PHASE_IDLE
        engine.current_bet = float(data.get("current_bet", engine.settings.get("default_bet", 25)))
        engine.split_count = _safe_int(data.get("split_count", 0), 0, 0, 3)
        engine.round_start_bankroll = float(data.get("round_start_bankroll", engine.player.bankroll))
        engine.round_report = str(data.get("round_report", ""))
        engine.dealer_hole_revealed = bool(data.get("dealer_hole_revealed", False))
        engine.history = [GameEvent.from_dict(event) for event in data.get("history", [])]
        engine.pending_messages = []
        if engine.player.hands and engine.active_hand_index >= len(engine.player.hands):
            engine.active_hand_index = max(0, len(engine.player.hands) - 1)
        return engine

    # ------------------------------------------------------------------
    # Internal logging
    # ------------------------------------------------------------------

    def _record(self, description: str):
        self.history.append(GameEvent(self.round_number, description))


# =============================================================================
# TKINTER UI
# =============================================================================


COLORS = {
    "bg": "#111827",
    "panel": "#1f2937",
    "panel2": "#273449",
    "text": "#f9fafb",
    "muted": "#9ca3af",
    "accent": "#f59e0b",
    "yellow": "#facc15",
    "green": "#22c55e",
    "red": "#ef4444",
    "blue": "#3b82f6",
    "purple": "#a855f7",
    "black": "#020617",
}


class BlackjackApp:
    """Main Tkinter application and controller for the Blackjack tutor."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Blackjack Teaching Simulator")
        self.root.geometry("1280x860")
        self.root.configure(bg=COLORS["bg"])
        self.root.resizable(True, True)

        self.engine = BlackjackGameEngine()
        self.current_game_log_path: str | None = None
        self.debug_mode = tk.BooleanVar(value=False)

        self.opt_num_decks = tk.IntVar(value=int(self.engine.settings["num_decks"]))
        self.opt_dealer_hits_soft_17 = tk.BooleanVar(value=bool(self.engine.settings["dealer_hits_soft_17"]))
        self.opt_starting_bankroll = tk.IntVar(value=int(self.engine.settings["starting_bankroll"]))
        self.opt_default_bet = tk.IntVar(value=int(self.engine.settings["default_bet"]))
        self.opt_surrender = tk.BooleanVar(value=bool(self.engine.settings["surrender_enabled"]))
        self.opt_insurance = tk.BooleanVar(value=bool(self.engine.settings["insurance_enabled"]))
        self.opt_double_after_split = tk.BooleanVar(value=bool(self.engine.settings["double_after_split"]))
        self.opt_coaching_enabled = tk.BooleanVar(value=bool(self.engine.settings["coaching_enabled"]))
        self.opt_blackjack_payout = tk.StringVar(value=str(self.engine.settings["blackjack_payout"]))
        self.bet_var = tk.StringVar(value=str(int(self.engine.settings["default_bet"])))

        self.hand_frames: list[tk.Frame] = []

        self._build_menu()
        self._build_ui()
        self._start_persistent_game_log("blackjack_teaching_game")
        self._log_welcome()
        self._refresh_all()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_menu(self):
        menu_bar = tk.Menu(self.root)

        game_menu = tk.Menu(menu_bar, tearoff=False)
        game_menu.add_command(label="New Game", command=self._new_game)
        game_menu.add_command(label="New Round", command=self._new_round)
        game_menu.add_separator()
        game_menu.add_command(label="Save Game", command=self._save_game)
        game_menu.add_command(label="Load Game", command=self._load_game)
        game_menu.add_separator()
        game_menu.add_command(label="View History", command=self._show_history)
        game_menu.add_command(label="View Strategy Help", command=self._show_strategy_help)
        game_menu.add_separator()
        game_menu.add_command(label="Quit", command=self._on_close)
        menu_bar.add_cascade(label="Game", menu=game_menu)

        options_menu = tk.Menu(menu_bar, tearoff=False)
        options_menu.add_checkbutton(
            label="Coaching (Tutor Hints & Lessons)",
            variable=self.opt_coaching_enabled,
            command=self._toggle_coaching,
        )
        options_menu.add_separator()
        options_menu.add_command(label="Number of Decks...", command=self._set_num_decks)
        options_menu.add_checkbutton(
            label="Dealer Hits Soft 17",
            variable=self.opt_dealer_hits_soft_17,
            command=self._apply_settings_from_options,
        )
        options_menu.add_checkbutton(
            label="Double After Split",
            variable=self.opt_double_after_split,
            command=self._apply_settings_from_options,
        )
        options_menu.add_command(label="Blackjack Payout...", command=self._set_blackjack_payout)
        options_menu.add_separator()
        options_menu.add_command(label="Starting Bankroll...", command=self._set_starting_bankroll)
        options_menu.add_command(label="Default Bet...", command=self._set_default_bet)
        options_menu.add_separator()
        options_menu.add_checkbutton(
            label="Enable Surrender (strategy-aware only)",
            variable=self.opt_surrender,
            command=self._apply_settings_from_options,
        )
        options_menu.add_checkbutton(
            label="Enable Insurance (reserved)",
            variable=self.opt_insurance,
            command=self._apply_settings_from_options,
        )
        menu_bar.add_cascade(label="Options", menu=options_menu)

        debug_menu = tk.Menu(menu_bar, tearoff=False)
        debug_menu.add_checkbutton(label="Debug Mode", variable=self.debug_mode, command=self._debug_toggled)
        debug_menu.add_separator()
        debug_menu.add_command(label="Inspect Game State", command=self._debug_inspect_state)
        debug_menu.add_command(label="Force Player Hand", command=self._debug_force_player_hand)
        debug_menu.add_command(label="Force Dealer Upcard", command=self._debug_force_dealer_upcard)
        debug_menu.add_command(label="Force Dealer Hole Card", command=self._debug_force_dealer_hole)
        debug_menu.add_command(label="Shuffle Shoe", command=self._debug_shuffle_shoe)
        debug_menu.add_command(label="Set Bankroll", command=self._debug_set_bankroll)
        debug_menu.add_command(label="Force Round Resolution", command=self._debug_force_resolution)
        debug_menu.add_command(label="Peek Shoe", command=self._debug_peek_shoe)
        menu_bar.add_cascade(label="Debug", menu=debug_menu)

        self.root.config(menu=menu_bar)

    def _build_ui(self):
        top = tk.Frame(self.root, bg=COLORS["bg"])
        top.pack(fill=tk.X, padx=10, pady=(8, 2))

        title = tk.Label(
            top,
            text="♠ Blackjack Teaching Simulator",
            font=("Arial", 21, "bold"),
            bg=COLORS["bg"],
            fg=COLORS["accent"],
        )
        title.pack(side=tk.LEFT)

        self.phase_lbl = tk.Label(top, text="", font=("Arial", 13, "bold"), bg=COLORS["bg"], fg=COLORS["yellow"])
        self.phase_lbl.pack(side=tk.RIGHT)

        content = tk.Frame(self.root, bg=COLORS["bg"])
        content.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        left = tk.Frame(content, bg=COLORS["bg"])
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_table_area(left)
        self._build_controls(left)
        self._build_feedback(left)
        self._build_log_panel(content)

    def _build_table_area(self, parent: tk.Widget):
        table = tk.Frame(parent, bg=COLORS["panel"], relief=tk.RIDGE, bd=2)
        table.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        dealer_header = tk.Frame(table, bg=COLORS["panel"])
        dealer_header.pack(fill=tk.X, padx=10, pady=(8, 2))
        tk.Label(
            dealer_header,
            text="Dealer",
            font=("Arial", 15, "bold"),
            bg=COLORS["panel"],
            fg=COLORS["red"],
        ).pack(side=tk.LEFT)
        self.dealer_total_lbl = tk.Label(dealer_header, text="", font=("Arial", 12, "bold"), bg=COLORS["panel"], fg=COLORS["text"])
        self.dealer_total_lbl.pack(side=tk.RIGHT)

        self.dealer_cards_lbl = tk.Label(
            table,
            text="No round started.",
            font=("Consolas", 18, "bold"),
            bg=COLORS["panel"],
            fg=COLORS["text"],
            anchor=tk.W,
            justify=tk.LEFT,
        )
        self.dealer_cards_lbl.pack(fill=tk.X, padx=14, pady=(0, 12))

        sep = tk.Frame(table, bg=COLORS["panel2"], height=2)
        sep.pack(fill=tk.X, padx=8, pady=4)

        player_header = tk.Frame(table, bg=COLORS["panel"])
        player_header.pack(fill=tk.X, padx=10, pady=(8, 2))
        tk.Label(
            player_header,
            text="Player Hands",
            font=("Arial", 15, "bold"),
            bg=COLORS["panel"],
            fg=COLORS["green"],
        ).pack(side=tk.LEFT)
        self.bankroll_lbl = tk.Label(player_header, text="", font=("Arial", 12, "bold"), bg=COLORS["panel"], fg=COLORS["yellow"])
        self.bankroll_lbl.pack(side=tk.RIGHT)

        self.hands_container = tk.Frame(table, bg=COLORS["panel"])
        self.hands_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(2, 10))

        shoe_bar = tk.Frame(table, bg=COLORS["panel2"])
        shoe_bar.pack(fill=tk.X, padx=8, pady=(0, 8))
        self.shoe_lbl = tk.Label(shoe_bar, text="", font=("Arial", 10), bg=COLORS["panel2"], fg=COLORS["muted"])
        self.shoe_lbl.pack(side=tk.LEFT, padx=8, pady=4)
        self.settings_lbl = tk.Label(shoe_bar, text="", font=("Arial", 10), bg=COLORS["panel2"], fg=COLORS["muted"])
        self.settings_lbl.pack(side=tk.RIGHT, padx=8, pady=4)

    def _build_controls(self, parent: tk.Widget):
        controls = tk.Frame(parent, bg=COLORS["bg"])
        controls.pack(fill=tk.X, pady=5)

        bet_box = tk.Frame(controls, bg=COLORS["panel"], relief=tk.RIDGE, bd=1)
        bet_box.pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(bet_box, text="Bet", bg=COLORS["panel"], fg=COLORS["text"], font=("Arial", 10, "bold")).pack(side=tk.LEFT, padx=(8, 4))
        self.bet_spin = tk.Spinbox(
            bet_box,
            from_=1,
            to=100000,
            increment=5,
            width=8,
            textvariable=self.bet_var,
            font=("Arial", 10),
        )
        self.bet_spin.pack(side=tk.LEFT, padx=4, pady=5)

        self.new_round_btn = self._make_button(controls, "New Round", COLORS["accent"], self._new_round, fg=COLORS["black"])
        self.hit_btn = self._make_button(controls, "Hit", COLORS["blue"], lambda: self._player_action("Hit"))
        self.stand_btn = self._make_button(controls, "Stand", COLORS["green"], lambda: self._player_action("Stand"))
        self.double_btn = self._make_button(controls, "Double", COLORS["purple"], lambda: self._player_action("Double"))
        self.split_btn = self._make_button(controls, "Split", COLORS["yellow"], lambda: self._player_action("Split"), fg=COLORS["black"])
        self.new_game_btn = self._make_button(controls, "New Game", COLORS["red"], self._new_game)

    def _make_button(self, parent: tk.Widget, text: str, bg: str, command, fg: str = "white") -> tk.Button:
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            font=("Arial", 10, "bold"),
            relief=tk.FLAT,
            padx=10,
            pady=5,
            disabledforeground="#777777",
        )
        btn.pack(side=tk.LEFT, padx=3)
        return btn

    def _build_feedback(self, parent: tk.Widget):
        feedback_outer = tk.Frame(parent, bg=COLORS["bg"])
        feedback_outer.pack(fill=tk.BOTH, expand=False, pady=(4, 0))

        rec_frame = tk.Frame(feedback_outer, bg=COLORS["panel"], relief=tk.RIDGE, bd=1)
        rec_frame.pack(fill=tk.X, pady=(0, 5))
        self.recommendation_title_lbl = tk.Label(
            rec_frame,
            text="Current Tutor Recommendation",
            font=("Arial", 11, "bold"),
            bg=COLORS["panel"],
            fg=COLORS["yellow"],
        )
        self.recommendation_title_lbl.pack(anchor=tk.W, padx=8, pady=(6, 0))
        self.recommendation_text = tk.Text(
            rec_frame,
            height=4,
            wrap=tk.WORD,
            font=("Arial", 10),
            bg=COLORS["panel"],
            fg=COLORS["text"],
            relief=tk.FLAT,
            bd=0,
        )
        self.recommendation_text.pack(fill=tk.X, padx=8, pady=(2, 8))
        self.recommendation_text.config(state=tk.DISABLED)

        report_frame = tk.Frame(feedback_outer, bg=COLORS["panel"], relief=tk.RIDGE, bd=1)
        report_frame.pack(fill=tk.BOTH, expand=True)
        self.analysis_title_lbl = tk.Label(
            report_frame,
            text="Round Analysis / What You Did Right / What To Improve",
            font=("Arial", 11, "bold"),
            bg=COLORS["panel"],
            fg=COLORS["accent"],
        )
        self.analysis_title_lbl.pack(anchor=tk.W, padx=8, pady=(6, 0))
        self.analysis_box = scrolledtext.ScrolledText(
            report_frame,
            height=10,
            wrap=tk.WORD,
            font=("Arial", 10),
            bg="#0d1320",
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief=tk.FLAT,
        )
        self.analysis_box.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    def _build_log_panel(self, parent: tk.Widget):
        right = tk.Frame(parent, bg=COLORS["panel"], width=420)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(8, 0))
        right.pack_propagate(False)

        tk.Label(right, text="Game Log", font=("Arial", 12, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor=tk.W, padx=6, pady=4)
        self.log_box = scrolledtext.ScrolledText(
            right,
            width=50,
            wrap=tk.WORD,
            font=("Consolas", 9),
            bg="#0d1320",
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief=tk.FLAT,
        )
        self.log_box.pack(fill=tk.BOTH, expand=True, padx=5, pady=4)

        log_buttons = tk.Frame(right, bg=COLORS["panel"])
        log_buttons.pack(fill=tk.X, padx=5, pady=4)
        tk.Button(log_buttons, text="Clear Visible", command=self._clear_log, bg=COLORS["panel2"], fg=COLORS["text"], relief=tk.FLAT).pack(side=tk.LEFT)
        tk.Button(log_buttons, text="Copy Log", command=self._copy_log, bg=COLORS["panel2"], fg=COLORS["text"], relief=tk.FLAT).pack(side=tk.LEFT, padx=5)
        tk.Button(log_buttons, text="Open Log File", command=self._open_log_file, bg=COLORS["panel2"], fg=COLORS["text"], relief=tk.FLAT).pack(side=tk.LEFT)

    # ------------------------------------------------------------------
    # Game commands
    # ------------------------------------------------------------------

    def _new_game(self):
        if self.engine.phase != PHASE_IDLE:
            ok = messagebox.askyesno("New Game", "Start a new game and reset bankroll/history?")
            if not ok:
                return
        self._apply_settings_from_options()
        self.engine.start_new_game()
        self.bet_var.set(str(int(float(self.engine.settings.get("default_bet", 25)))))
        self._start_persistent_game_log("blackjack_teaching_game")
        self._clear_log()
        self._log_welcome()
        self.log("New game started. Use New Round to deal.")
        self._set_analysis("New game started. Choose a bet and click New Round.")
        self._refresh_all()

    def _new_round(self):
        self._apply_settings_from_options()
        ok, msgs = self.engine.start_round(self.bet_var.get())
        self._log_messages(msgs)
        if not ok:
            messagebox.showwarning("New Round", msgs[0] if msgs else "Could not start round.")
        else:
            if self.engine.coaching_enabled():
                self._set_analysis("Round started. Follow the tutor recommendation, then compare your decisions after the round.")
            else:
                self._set_analysis("Round started. Coaching is off — play it straight.")
        self._refresh_all()
        if self.engine.phase == PHASE_ROUND_OVER:
            self._show_round_report()

    def _player_action(self, action: str):
        ok, msgs = self.engine.player_action(action)
        self._log_messages(msgs)
        if not ok:
            messagebox.showwarning("Action Not Available", msgs[0] if msgs else f"Could not {action}.")
        self._refresh_all()
        if self.engine.phase == PHASE_ROUND_OVER:
            self._show_round_report()

    # ------------------------------------------------------------------
    # Refresh/render
    # ------------------------------------------------------------------

    def _refresh_all(self):
        self._refresh_dealer()
        self._refresh_player_hands()
        self._refresh_status_labels()
        self._refresh_recommendation()
        self._refresh_buttons()
        self.analysis_title_lbl.config(
            text="Round Analysis / What You Did Right / What To Improve"
            if self.engine.coaching_enabled()
            else "Round Results"
        )

    def _refresh_dealer(self):
        hand = self.engine.dealer_hand
        if not hand.cards:
            self.dealer_cards_lbl.config(text="No cards dealt.")
            self.dealer_total_lbl.config(text="")
            return
        labels: list[str] = []
        for idx, card in enumerate(hand.cards):
            if idx == 1 and not self.engine.dealer_hole_revealed and self.engine.phase not in {PHASE_ROUND_OVER, PHASE_DEALER}:
                labels.append("[Hidden]")
            else:
                labels.append(card.short_label)
        self.dealer_cards_lbl.config(text="   ".join(labels))
        if self.engine.dealer_hole_revealed or self.engine.phase in {PHASE_ROUND_OVER, PHASE_DEALER}:
            self.dealer_total_lbl.config(text=f"Total: {hand.summary_label()}")
        else:
            up = self.engine.dealer_upcard()
            self.dealer_total_lbl.config(text=f"Showing: {up.short_label} ({'Ace/11' if up.rank == 'A' else up.blackjack_value})")

    def _refresh_player_hands(self):
        for widget in self.hands_container.winfo_children():
            widget.destroy()
        self.hand_frames = []

        if not self.engine.player.hands:
            tk.Label(
                self.hands_container,
                text="No active hand. Click New Round to deal.",
                font=("Arial", 13),
                bg=COLORS["panel"],
                fg=COLORS["muted"],
            ).pack(anchor=tk.W, padx=8, pady=8)
            return

        for idx, hand in enumerate(self.engine.player.hands):
            active = idx == self.engine.active_hand_index and self.engine.phase == PHASE_PLAYER
            frame = tk.Frame(
                self.hands_container,
                bg=COLORS["panel2"] if active else COLORS["panel"],
                relief=tk.RIDGE if active else tk.FLAT,
                bd=3 if active else 1,
                padx=8,
                pady=6,
            )
            frame.pack(fill=tk.X, padx=4, pady=4)
            self.hand_frames.append(frame)

            top = tk.Frame(frame, bg=frame["bg"])
            top.pack(fill=tk.X)
            title = f"▶ Hand {idx + 1}" if active else f"Hand {idx + 1}"
            if hand.from_split:
                title += " [split]"
            if hand.doubled:
                title += " [doubled]"
            tk.Label(top, text=title, font=("Arial", 11, "bold"), bg=frame["bg"], fg=COLORS["yellow"] if active else COLORS["text"]).pack(side=tk.LEFT)
            tk.Label(top, text=f"Bet: {_money(hand.bet)}", font=("Arial", 10, "bold"), bg=frame["bg"], fg=COLORS["green"]).pack(side=tk.RIGHT)

            card_line = hand.display_cards()
            tk.Label(frame, text=card_line, font=("Consolas", 16, "bold"), bg=frame["bg"], fg=COLORS["text"]).pack(anchor=tk.W)
            status = hand.summary_label()
            if hand.complete and not hand.result:
                status += " — complete"
            if hand.result:
                status += f" — {hand.result}"
            tk.Label(frame, text=status, font=("Arial", 10), bg=frame["bg"], fg=COLORS["muted"], wraplength=760, justify=tk.LEFT).pack(anchor=tk.W)

    def _refresh_status_labels(self):
        phase_names = {
            PHASE_IDLE: "Idle",
            PHASE_PLAYER: f"Round {self.engine.round_number} — Your decision",
            PHASE_DEALER: f"Round {self.engine.round_number} — Dealer plays",
            PHASE_ROUND_OVER: f"Round {self.engine.round_number} — Complete",
        }
        self.phase_lbl.config(text=phase_names.get(self.engine.phase, self.engine.phase))
        self.bankroll_lbl.config(text=f"Bankroll: {_money(self.engine.player.bankroll)} chips")
        self.shoe_lbl.config(
            text=f"Shoe: {self.engine.shoe.cards_remaining()} cards | Discard: {len(self.engine.shoe.discard)} cards | Splits used: {self.engine.split_count}/{self.engine.settings.get('max_splits', 3)}"
        )
        dealer_rule = "Dealer hits soft 17" if self.engine.settings.get("dealer_hits_soft_17") else "Dealer stands soft 17"
        self.settings_lbl.config(
            text=f"{self.engine.settings.get('num_decks', 6)} decks | {dealer_rule} | Blackjack pays {self.engine.settings.get('blackjack_payout', 1.5)}:1"
        )

    def _refresh_recommendation(self):
        self.recommendation_title_lbl.config(
            text="Current Tutor Recommendation" if self.engine.coaching_enabled() else "Coaching Off — Straight Play"
        )
        if not self.engine.coaching_enabled():
            if self.engine.phase == PHASE_ROUND_OVER:
                text = "Coaching is off. Playing straight — round is complete, results are below."
            elif self.engine.phase == PHASE_IDLE:
                text = "Coaching is off. Choose a bet and click New Round to play straight."
            else:
                text = "Coaching is off. No hints are given — it's your call."
            self._set_recommendation(text)
            return
        text = self.engine.current_recommendation_text()
        if not text:
            if self.engine.phase == PHASE_ROUND_OVER:
                text = "Round is complete. Review the analysis below, then start a new round."
            elif self.engine.phase == PHASE_IDLE:
                text = "Choose a bet and click New Round."
            else:
                text = "No recommendation available right now."
        self._set_recommendation(text)

    def _refresh_buttons(self):
        legal = set(self.engine.legal_actions())
        self.hit_btn.config(state=tk.NORMAL if "Hit" in legal else tk.DISABLED)
        self.stand_btn.config(state=tk.NORMAL if "Stand" in legal else tk.DISABLED)
        self.double_btn.config(state=tk.NORMAL if "Double" in legal else tk.DISABLED)
        self.split_btn.config(state=tk.NORMAL if "Split" in legal else tk.DISABLED)
        self.new_round_btn.config(state=tk.NORMAL if self.engine.phase in {PHASE_IDLE, PHASE_ROUND_OVER} else tk.DISABLED)
        self.bet_spin.config(state=tk.NORMAL if self.engine.phase in {PHASE_IDLE, PHASE_ROUND_OVER} else tk.DISABLED)

    def _set_recommendation(self, text: str):
        self.recommendation_text.config(state=tk.NORMAL)
        self.recommendation_text.delete("1.0", tk.END)
        self.recommendation_text.insert(tk.END, text)
        self.recommendation_text.config(state=tk.DISABLED)

    def _set_analysis(self, text: str):
        self.analysis_box.config(state=tk.NORMAL)
        self.analysis_box.delete("1.0", tk.END)
        self.analysis_box.insert(tk.END, text)
        self.analysis_box.config(state=tk.NORMAL)

    def _show_round_report(self):
        if self.engine.round_report:
            self._set_analysis(self.engine.round_report)

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------

    def _blackjack_logs_dir(self) -> str:
        logs_dir = os.path.join(_script_dir(), "blackjack_logs")
        os.makedirs(logs_dir, exist_ok=True)
        return logs_dir

    def _blackjack_saves_dir(self) -> str:
        saves_dir = os.path.join(_script_dir(), "blackjack_saves")
        os.makedirs(saves_dir, exist_ok=True)
        return saves_dir

    def _start_persistent_game_log(self, title: str):
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{stamp}_{title}.txt"
        self.current_game_log_path = os.path.join(self._blackjack_logs_dir(), filename)
        try:
            with open(self.current_game_log_path, "w", encoding="utf-8") as handle:
                handle.write("BLACKJACK TEACHING SIMULATOR LOG\n")
                handle.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                handle.write(f"Log file: {self.current_game_log_path}\n")
                handle.write(f"Settings: {json.dumps(self.engine.settings, sort_keys=True)}\n\n")
        except OSError as exc:
            self.current_game_log_path = None
            messagebox.showwarning("Log Warning", f"Could not create log file:\n{exc}")

    def _finish_persistent_game_log(self):
        if not self.current_game_log_path:
            return
        try:
            with open(self.current_game_log_path, "a", encoding="utf-8") as handle:
                handle.write("\n" + "=" * 60 + "\n")
                handle.write("SESSION CLOSED\n")
                handle.write(f"Ended: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                handle.write(f"Final bankroll: {_money(self.engine.player.bankroll)}\n")
                handle.write("=" * 60 + "\n")
        except OSError:
            pass

    def _write_persistent_game_log(self, msg: str):
        if not self.current_game_log_path:
            return
        try:
            with open(self.current_game_log_path, "a", encoding="utf-8") as handle:
                handle.write(msg + "\n")
        except OSError:
            pass

    def log(self, msg: str):
        self.log_box.insert(tk.END, msg + "\n")
        self.log_box.see(tk.END)
        self._write_persistent_game_log(msg)

    def _log_messages(self, msgs: list[str]):
        for msg in msgs:
            self.log(str(msg))

    def _clear_log(self):
        self.log_box.delete("1.0", tk.END)

    def _copy_log(self):
        text = self.log_box.get("1.0", tk.END)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("Copied", "Visible log copied to clipboard.")

    def _open_log_file(self):
        if not self.current_game_log_path or not os.path.isfile(self.current_game_log_path):
            messagebox.showinfo("Open Log", "No log file exists yet.")
            return
        try:
            os.startfile(self.current_game_log_path)  # type: ignore[attr-defined]
        except AttributeError:
            webbrowser.open(Path(self.current_game_log_path).as_uri())
        except OSError as exc:
            messagebox.showerror("Open Log", f"Could not open log file:\n{exc}")

    def _log_welcome(self):
        self.log("╔════════════════════════════════════════════════╗")
        self.log("║      BLACKJACK TEACHING SIMULATOR             ║")
        self.log("╚════════════════════════════════════════════════╝")
        self.log("Educational play-money Blackjack. No real gambling.")
        self.log("Use New Round to deal. The tutor explains each decision.")
        self.log("Toggle Options > Coaching to turn off hints/lessons and play straight.")
        self.log(f"Game log file: {self.current_game_log_path}")
        self.log("")

    # ------------------------------------------------------------------
    # Save/load/history/help
    # ------------------------------------------------------------------

    def _save_game(self):
        path = filedialog.asksaveasfilename(
            initialdir=self._blackjack_saves_dir(),
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Save Blackjack Game",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(self.engine.to_dict(), handle, indent=2)
            self.log(f"Game saved to: {path}")
            messagebox.showinfo("Saved", f"Game saved to:\n{path}")
        except OSError as exc:
            messagebox.showerror("Save Failed", str(exc))

    def _load_game(self):
        path = filedialog.askopenfilename(
            initialdir=self._blackjack_saves_dir(),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Load Blackjack Game",
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            self.engine = BlackjackGameEngine.from_dict(data)
            self._sync_options_from_engine()
            self.bet_var.set(str(int(self.engine.current_bet)))
            self._start_persistent_game_log("loaded_blackjack_game")
            self._clear_log()
            self.log(f"Game loaded from: {path}")
            self.log(f"Round: {self.engine.round_number} | Phase: {self.engine.phase}")
            if self.engine.round_report:
                self._set_analysis(self.engine.round_report)
            self._refresh_all()
        except (OSError, json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            messagebox.showerror("Load Failed", f"Could not load save file:\n{exc}")

    def _show_history(self):
        win = tk.Toplevel(self.root)
        win.title("Game History")
        win.geometry("760x520")
        win.configure(bg=COLORS["bg"])
        text = scrolledtext.ScrolledText(win, font=("Consolas", 9), bg="#0d1320", fg=COLORS["text"], wrap=tk.WORD)
        text.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        for event in self.engine.history:
            stamp = datetime.fromtimestamp(event.timestamp).strftime("%H:%M:%S")
            text.insert(tk.END, f"[{stamp}] R{event.round_number:03d}: {event.description}\n")
        text.config(state=tk.DISABLED)

    def _show_strategy_help(self):
        help_text = """
BLACKJACK BASIC STRATEGY HELP

Core idea:
Your move depends on your hand total and the dealer's visible upcard. Dealer 2-6 is usually weak. Dealer 7-Ace is usually stronger.

Hard totals:
• Hard 17+: Stand.
• Hard 13-16: Stand against dealer 2-6, otherwise Hit.
• Hard 12: Stand against dealer 4-6, otherwise Hit.
• Hard 11: Double if allowed, otherwise Hit.
• Hard 10: Double against dealer 2-9 if allowed, otherwise Hit.
• Hard 9: Double against dealer 3-6 if allowed, otherwise Hit.
• Hard 8 or less: Hit.

Soft totals:
A soft hand has an Ace counted as 11. One hit cannot bust the hand because the Ace can become 1.
• Soft 20+: Stand.
• Soft 19: Stand, usually double against dealer 6 if allowed.
• Soft 18: Double vs 3-6, stand vs 2/7/8, hit vs 9/10/Ace.
• Soft 17 or lower: Hit, with doubles in favorable dealer-weak spots.

Pairs:
• Always split Aces and 8s.
• Never split 10s.
• Never split 5s; play as hard 10.
• Split 9s vs 2-6, 8, 9; stand otherwise.
• Split 7s vs 2-7.
• Split 6s vs 2-6.
• Split 4s only vs 5-6 when double-after-split is allowed.
• Split 2s/3s vs 2-7.
""".strip()
        win = tk.Toplevel(self.root)
        win.title("Strategy Help")
        win.geometry("680x620")
        win.configure(bg=COLORS["bg"])
        text = scrolledtext.ScrolledText(win, font=("Arial", 10), bg=COLORS["panel"], fg=COLORS["text"], wrap=tk.WORD)
        text.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        text.insert(tk.END, help_text)
        text.config(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # Options
    # ------------------------------------------------------------------

    def _apply_settings_from_options(self):
        self.engine.settings["num_decks"] = max(1, int(self.opt_num_decks.get()))
        self.engine.settings["dealer_hits_soft_17"] = bool(self.opt_dealer_hits_soft_17.get())
        self.engine.settings["starting_bankroll"] = max(1, int(self.opt_starting_bankroll.get()))
        self.engine.settings["default_bet"] = max(1, int(self.opt_default_bet.get()))
        self.engine.settings["surrender_enabled"] = bool(self.opt_surrender.get())
        self.engine.settings["insurance_enabled"] = bool(self.opt_insurance.get())
        self.engine.settings["double_after_split"] = bool(self.opt_double_after_split.get())
        self.engine.settings["coaching_enabled"] = bool(self.opt_coaching_enabled.get())
        try:
            payout = float(self.opt_blackjack_payout.get())
        except ValueError:
            payout = 1.5
        self.engine.settings["blackjack_payout"] = max(1.0, min(3.0, payout))
        self._refresh_all()

    def _sync_options_from_engine(self):
        self.opt_num_decks.set(int(self.engine.settings.get("num_decks", 6)))
        self.opt_dealer_hits_soft_17.set(bool(self.engine.settings.get("dealer_hits_soft_17", False)))
        self.opt_starting_bankroll.set(int(float(self.engine.settings.get("starting_bankroll", 1000))))
        self.opt_default_bet.set(int(float(self.engine.settings.get("default_bet", 25))))
        self.opt_surrender.set(bool(self.engine.settings.get("surrender_enabled", False)))
        self.opt_insurance.set(bool(self.engine.settings.get("insurance_enabled", False)))
        self.opt_double_after_split.set(bool(self.engine.settings.get("double_after_split", True)))
        self.opt_coaching_enabled.set(bool(self.engine.settings.get("coaching_enabled", True)))
        self.opt_blackjack_payout.set(str(self.engine.settings.get("blackjack_payout", 1.5)))

    def _toggle_coaching(self):
        self._apply_settings_from_options()
        state = "ON" if self.opt_coaching_enabled.get() else "OFF"
        self.log(f"Coaching (tutor hints & lessons): {state}")
        self._refresh_all()

    def _set_num_decks(self):
        if self.engine.phase not in {PHASE_IDLE, PHASE_ROUND_OVER}:
            messagebox.showinfo("Number of Decks", "Change deck count between rounds only.")
            return
        value = simpledialog.askinteger("Number of Decks", "Decks in shoe:", parent=self.root, minvalue=1, maxvalue=12, initialvalue=self.opt_num_decks.get())
        if value is None:
            return
        self.opt_num_decks.set(value)
        self._apply_settings_from_options()
        self.engine.shoe = ShoeManager(num_decks=value)
        self.log(f"Number of decks set to {value}. Shoe rebuilt.")
        self._refresh_all()

    def _set_blackjack_payout(self):
        value = simpledialog.askfloat("Blackjack Payout", "Profit payout for Blackjack (1.5 means 3:2):", parent=self.root, minvalue=1.0, maxvalue=3.0, initialvalue=float(self.engine.settings.get("blackjack_payout", 1.5)))
        if value is None:
            return
        self.opt_blackjack_payout.set(str(value))
        self._apply_settings_from_options()
        self.log(f"Blackjack payout set to {value}:1 profit.")

    def _set_starting_bankroll(self):
        value = simpledialog.askinteger("Starting Bankroll", "Starting bankroll for new games:", parent=self.root, minvalue=1, maxvalue=1_000_000, initialvalue=self.opt_starting_bankroll.get())
        if value is None:
            return
        self.opt_starting_bankroll.set(value)
        self._apply_settings_from_options()
        self.log(f"Starting bankroll set to {_money(value)} for future new games.")

    def _set_default_bet(self):
        value = simpledialog.askinteger("Default Bet", "Default bet:", parent=self.root, minvalue=1, maxvalue=1_000_000, initialvalue=self.opt_default_bet.get())
        if value is None:
            return
        self.opt_default_bet.set(value)
        self.bet_var.set(str(value))
        self._apply_settings_from_options()
        self.log(f"Default bet set to {_money(value)}.")

    # ------------------------------------------------------------------
    # Debug tools
    # ------------------------------------------------------------------

    def _debug_allowed(self) -> bool:
        if self.debug_mode.get():
            return True
        messagebox.showwarning("Debug", "Enable Debug Mode first.")
        return False

    def _debug_toggled(self):
        self.log(f"DEBUG MODE: {'ON' if self.debug_mode.get() else 'OFF'}")

    def _debug_inspect_state(self):
        if not self._debug_allowed():
            return
        data = self.engine.to_dict()
        win = tk.Toplevel(self.root)
        win.title("Debug State")
        win.geometry("780x620")
        text = scrolledtext.ScrolledText(win, font=("Consolas", 9), bg="#0d1320", fg=COLORS["text"], wrap=tk.NONE)
        text.pack(fill=tk.BOTH, expand=True)
        text.insert(tk.END, json.dumps(data, indent=2))
        text.config(state=tk.DISABLED)

    def _debug_force_player_hand(self):
        if not self._debug_allowed():
            return
        raw = simpledialog.askstring(
            "Force Player Hand",
            "Cards like: A spades, 8 hearts\nRanks: A 2-10 J Q K; suits: spades hearts diamonds clubs",
            parent=self.root,
        )
        if raw is None:
            return
        cards = self._parse_cards(raw)
        if not cards:
            messagebox.showerror("Force Player Hand", "No valid cards found.")
            return
        msg = self.engine.force_active_player_hand(cards)
        self.log(msg)
        self._refresh_all()

    def _debug_force_dealer_upcard(self):
        if not self._debug_allowed():
            return
        card = self._ask_one_card("Force Dealer Upcard")
        if card is None:
            return
        self.log(self.engine.force_dealer_upcard(card))
        self._refresh_all()

    def _debug_force_dealer_hole(self):
        if not self._debug_allowed():
            return
        card = self._ask_one_card("Force Dealer Hole Card")
        if card is None:
            return
        self.log(self.engine.force_dealer_hole_card(card))
        self._refresh_all()

    def _debug_shuffle_shoe(self):
        if not self._debug_allowed():
            return
        self.engine.shoe.shuffle()
        self.log("DEBUG: Shoe shuffled.")
        self._refresh_all()

    def _debug_set_bankroll(self):
        if not self._debug_allowed():
            return
        value = simpledialog.askfloat("Set Bankroll", "New bankroll:", parent=self.root, minvalue=0, initialvalue=self.engine.player.bankroll)
        if value is None:
            return
        self.log(self.engine.set_bankroll(value))
        self._refresh_all()

    def _debug_force_resolution(self):
        if not self._debug_allowed():
            return
        msgs = self.engine.force_round_resolution()
        self._log_messages(msgs)
        self._refresh_all()
        if self.engine.phase == PHASE_ROUND_OVER:
            self._show_round_report()

    def _debug_peek_shoe(self):
        if not self._debug_allowed():
            return
        cards = self.engine.shoe.peek(20)
        self.log("DEBUG: Next shoe cards: " + ", ".join(card.short_label for card in cards))

    def _ask_one_card(self, title: str) -> PlayingCard | None:
        raw = simpledialog.askstring(title, "Enter one card, e.g. A spades or 10 hearts:", parent=self.root)
        if raw is None:
            return None
        cards = self._parse_cards(raw)
        if not cards:
            messagebox.showerror(title, "No valid card found.")
            return None
        return cards[0]

    def _parse_cards(self, raw: str) -> list[PlayingCard]:
        cards: list[PlayingCard] = []
        chunks = [chunk.strip() for chunk in raw.replace(";", ",").split(",") if chunk.strip()]
        suit_aliases = {
            "s": "spades",
            "spade": "spades",
            "spades": "spades",
            "♠": "spades",
            "h": "hearts",
            "heart": "hearts",
            "hearts": "hearts",
            "♥": "hearts",
            "d": "diamonds",
            "diamond": "diamonds",
            "diamonds": "diamonds",
            "♦": "diamonds",
            "c": "clubs",
            "club": "clubs",
            "clubs": "clubs",
            "♣": "clubs",
        }
        rank_aliases = {
            "a": "A",
            "ace": "A",
            "j": "J",
            "jack": "J",
            "q": "Q",
            "queen": "Q",
            "k": "K",
            "king": "K",
        }
        for chunk in chunks:
            parts = chunk.replace("-", " ").split()
            if not parts:
                continue
            rank_raw = parts[0].lower().strip()
            suit_raw = parts[1].lower().strip() if len(parts) > 1 else "spades"
            rank = rank_aliases.get(rank_raw, rank_raw.upper())
            if rank not in RANKS:
                continue
            suit = suit_aliases.get(suit_raw)
            if suit is None:
                continue
            cards.append(PlayingCard(rank=rank, suit=suit, deck_index=0, card_id=f"debug:{rank}:{suit}:{time.time_ns()}"))
        return cards

    # ------------------------------------------------------------------
    # Close
    # ------------------------------------------------------------------

    def _on_close(self):
        self._finish_persistent_game_log()
        self.root.destroy()


# =============================================================================
# ENTRY POINT
# =============================================================================


def main():
    root = tk.Tk()
    BlackjackApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
