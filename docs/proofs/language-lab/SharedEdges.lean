import Std

/- A calendar entry y stands for the adjacent pair (y, y+1).
   The caller supplies one entry per eligible year in the requested window.
   A leader is absent for a missing, zero or tied pair. -/
namespace LanguageLab

abbrev Leaders := Nat → Option Bool

def edge (s : Leaders) (y : Nat) : Bool :=
  (s y).isSome && (s (y + 1)).isSome

def shared (years : List Nat) (series : List Leaders) : List Nat :=
  years.filter fun y => series.all fun s => edge s y

def changes (edges : List Nat) (s : Leaders) : Option Nat :=
  if edges.isEmpty then none
  else some (edges.filter fun y => s y != s (y + 1)).length

theorem only_adjacent (years : List Nat) (series : List Leaders)
    (s : Leaders) (hs : s ∈ series) (y : Nat) (hy : y ∈ shared years series) :
    (s y).isSome = true ∧ (s (y + 1)).isSome = true := by
  have all := List.all_eq_true.mp (List.mem_filter.mp hy).2
  exact Bool.and_eq_true_iff.mp (all s hs)

theorem adding_series (years : List Nat) (series : List Leaders) (s : Leaders) :
    shared years (s :: series) = (shared years series).filter (edge s) := by
  simp [shared, List.filter_filter]

theorem support_nonincreasing (years : List Nat) (series : List Leaders) (s : Leaders) :
    (shared years (s :: series)).length ≤ (shared years series).length := by
  rw [adding_series]
  exact List.length_filter_le _ _

theorem missing_breaks_both (years : List Nat) (series : List Leaders)
    (s : Leaders) (hs : s ∈ series) (y : Nat) (hole : s (y + 1) = none) :
    y ∉ shared years series ∧ (y + 1) ∉ shared years series := by
  constructor
  · intro h
    have h' := (only_adjacent years series s hs y h).2
    simp [hole] at h'
  · intro h
    have h' := (only_adjacent years series s hs (y+1) h).1
    simp [hole] at h'

theorem absent_without_support (s : Leaders) : changes [] s = none := by
  rfl

theorem count_bound (s : Leaders) (edges : List Nat) (n : Nat)
    (h : changes edges s = some n) : 0 < edges.length ∧ n ≤ edges.length := by
  cases edges with
  | nil => simp [changes] at h
  | cons y ys =>
    simp [changes] at h
    subst n
    exact ⟨Nat.zero_lt_succ _, List.length_filter_le _ _⟩

-- Comparing a/d with b/d by cross multiplication preserves order for d > 0.
theorem positive_common_denominator (a b d : Nat) (hd : 0 < d) :
    a * d < b * d ↔ a < b := Nat.mul_lt_mul_right hd

-- A change of exposure can reverse the order for unchanged positive counts.
example : (2 : Nat) < 3 ∧ 2 * 20 > 3 * 10 := by decide

-- Two internal pair orders leave four other pairwise comparisons unconstrained.
-- In these two years both designated pairs and the overall leader stay fixed.
example : (9 : Nat) > 6 ∧ 5 > 2 ∧ 9 > 4 ∧ 7 > 2 ∧ 6 > 5 ∧ 4 < 7 := by decide

-- A unique winner changing from i to j implies a strict pairwise reversal.
theorem leader_change_is_reversal {α : Type} (a b : α → Nat) (i j : α)
    (hi : ∀ x, x ≠ i → a x < a i) (hj : ∀ x, x ≠ j → b x < b j) (h : i ≠ j) :
    a j < a i ∧ b i < b j := ⟨hi j (Ne.symm h), hj i h⟩

-- Illustration only. In two strata, one has 8 vs 2 and the other 3 vs 7.
-- Reweighting from 3:1 to 1:3 reverses the aggregate with fixed local ranks.
example : (8 : Nat) > 2 ∧ 3 < 7 ∧ 3 * 8 + 3 > 3 * 2 + 7 ∧
    8 + 3 * 3 < 2 + 3 * 7 := by decide

end LanguageLab
