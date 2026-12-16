import Std
namespace RankMeasures

-- With top size one, inertia and rank change partition comparable transitions.
theorem leader_inertia (stable switches total : Nat)
    (h : stable + switches = total) :
    stable = total - switches ∧ stable ≤ total ∧ switches ≤ total := by omega

-- Rows are normalized by all starting items. In an open system a unit may
-- leave the list, so a two-region row can legitimately have mass below one.
theorem row_counts (same other lost n : Nat) (h : same + other + lost = n) :
    same + other ≤ n ∧ (same + other = n ↔ lost = 0) := by omega

-- For a fixed-size top segment, the masses crossing its two boundaries
-- balance only after counting arrivals and departures outside the list.
theorem crossing_balance (top stay fall exit rise enter : Nat)
    (before : stay + fall + exit = top)
    (after : stay + rise + enter = top) :
    fall + exit = rise + enter := by omega

-- An inclusive end in a zero-based slice takes one extra element.
theorem inclusive_pair : 2/2 + 1 = (2 : Nat) := by decide
theorem inclusive_triple : 3/2 + 1 = (2 : Nat) := by decide

-- With a complete regular panel the sum of adjacent changes in N_t telescopes.
def growth : List Int → Int
| [] => 0
| [_] => 0
| a :: b :: xs => b - a + growth (b :: xs)

def finalValue (start : Int) : List Int → Int
| [] => start
| h :: t => finalValue h t

theorem telescope (first : Int) (xs : List Int) :
    growth (first :: xs) = finalValue first xs - first := by
  induction xs generalizing first with
  | nil => simp [growth, finalValue]
  | cons x tail ih =>
    rw [growth, ih, finalValue]
    omega
end RankMeasures
