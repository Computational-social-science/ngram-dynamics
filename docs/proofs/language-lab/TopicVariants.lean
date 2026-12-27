import Std

namespace TopicVariants

/-- The eligible unit is the pair of adjacent years ending at y+1. -/
def edge (eligible : Nat → Bool) (y : Nat) :=
  eligible y && eligible (y + 1)

theorem gap_breaks_both (usable : Nat → Bool) (y : Nat)
    (missing : usable (y + 1) = false) :
    edge usable y = false ∧ edge usable (y + 1) = false := by
  simp [edge, missing]

def matched (a b : Nat → Bool) (calendar : List Nat) :=
  calendar.filter (fun y => edge a y && edge b y)

theorem paired_only (a b : Nat → Bool) (ys : List Nat) (y : Nat)
    (h : y ∈ matched a b ys) :
    edge a y = true ∧ edge b y = true :=
  Bool.and_eq_true_iff.mp (List.mem_filter.mp h).2

/-- Counts in a replacement arm cannot identify a paired difference on empty support. -/
def pairedDelta (a b : Nat → Bool) (ys : List Nat) (old new : Nat → Int) : Option Int :=
  let common := matched a b ys
  if common.isEmpty then none else some ((common.map fun y => new y - old y).sum)

theorem empty_baseline (b : Nat → Bool) (ys : List Nat) (old new : Nat → Int) :
    pairedDelta (fun _ => false) b ys old new = none := by
  simp [pairedDelta, matched, edge]

def reversed (a b c d : Int) : Prop :=
  (a < b ∧ d < c) ∨ (b < a ∧ c < d)

/-- Two unaffected forms have the same reversal status on a matched edge. -/
theorem unchanged_pair (a b c d a' b' c' d' : Int)
    (ha : a = a') (hb : b = b') (hc : c = c') (hd : d = d') :
    reversed a b c d ↔ reversed a' b' c' d' := by
  subst_vars
  exact Iff.rfl

/-- On the same calendar, the two disjoint parts exhaust the replacement arm. -/
theorem support_partition (ys : List Nat) (a b : Nat → Bool) :
    (matched a b ys).length +
      (ys.filter (fun y => (!edge a y) && edge b y)).length =
      (ys.filter (fun y => edge b y)).length := by
  unfold matched
  induction ys with
  | nil => rfl
  | cons y ys ih =>
    cases h : edge a y <;> cases k : edge b y <;>
      simp [List.filter, h, k] <;> omega

end TopicVariants
