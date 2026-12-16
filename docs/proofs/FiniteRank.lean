import Std
namespace FiniteRank

-- a ranks above and b below the tagged item. The n² ordered choices
-- (source,destination) partition into direct reinsertion, untouched,
-- shifted up, and shifted down, including self-reinsertion.
theorem insertion_partition (a b : Nat) :
    (a+b+1) + (a*a+b*b) + a*(b+1) + (a+1)*b =
      (a+b+1)*(a+b+1) := by
  grind

-- Counting independent replacement choices after each move gives a
-- common survival factor. Counts can include replicated weighted events.
theorem replacement_partition (moves safe killed : Nat) :
    moves*safe + moves*killed = moves*(safe+killed) := by
  exact (Nat.left_distrib moves safe killed).symm

-- Losing the starting rank also includes moving to another visible rank.
theorem exit_change (same visibleOther hidden replaced total : Nat)
    (mass : same + visibleOther + hidden + replaced = total) :
    total - same = visibleOther + (hidden + replaced) ∧
    hidden + replaced ≤ total - same := by omega

-- In a closed pair, conditional on displacement, two of four ordered
-- choices switch the pair. For tau=u/(u+v), the one-step flip and stay
-- weights on denominator 2(u+v) are u and u+2v. Two microsteps give
-- exactly one flip for a changed leader, hence C = (1-(1-tau)^2)/2.
theorem binary_change (u v : Nat) :
    2 * (u*(u+2*v)+(u+2*v)*u) + (2*v)*(2*v) =
      (2*(u+v))*(2*(u+v)) := by
  grind

-- At fixed n, a two-interval survival calculation and SI S53 need
-- different replacement rates. This is the cleared numerator identity
-- n(2q-q²/n) = n(2q-q²)+(n-1)q², for q=u/d and n=m+1.
theorem two_interval_correction (m u d : Nat) :
    2*(m+1)*u*d + (m+1)*u*u =
      (m+1)*(2*u*d) + m*u*u + u*u := by
  grind

end FiniteRank
