import Std

namespace TemporalRank

-- A Boolean records which form occupies rank one of a strict pair.
def pos (firstLeads : Bool) : Int := if firstLeads then 1 else 2
def change (before after : Bool) : Int := if before == after then 0 else 1

-- On a closed two-item list a swap changes both positions,
-- the displacements sum to zero, and each moves exactly one step.
theorem opposite (x y : Bool) :
    (pos y - pos x) + (pos (!y) - pos (!x)) = 0 := by
  cases x <;> cases y <;> decide

theorem same_indicator (x y : Bool) :
    change x y = change (!x) (!y) ∧
    (pos y - pos x).natAbs = (change x y).toNat := by
  cases x <;> cases y <;> decide

-- In a list of fixed length n the number entering equals the number leaving.
theorem balanced_flow (n retained entered exited : Nat)
    (initial : retained + exited = n) (final : retained + entered = n) :
    entered = exited := by omega

theorem closed_zero_flux (n retained exited : Nat)
    (full : retained = n) (size : retained + exited = n) : exited = 0 := by omega

-- A gap cannot create a transition.
def changed (x y : Option Bool) : Option Int :=
  match x, y with
  | some a, some b => some (change a b)
  | _, _ => none

theorem gap (x : Option Bool) : changed x none = none ∧ changed none x = none := by
  cases x <;> simp [changed]

end TemporalRank
