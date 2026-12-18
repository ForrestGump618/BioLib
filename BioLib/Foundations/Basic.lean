import Mathlib.Basic.Real.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.FieldSimp
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Order.BigOperators.Group.Finset

/-!
# BioLib foundations

The shared vocabulary of the library: entities, compartments, quantities, contexts,
interventions and models.

Design rules that the rest of the library obeys:

* Mathematical structure comes from Mathlib (`ℝ`, `Finset` sums, order, powers); BioLib
  does not re-implement it.
* Physical constraints that the *meaning* of a quantity imposes — amounts are
  nonnegative, time runs forward — are carried by the types (`Amount`) or by explicit
  hypotheses, never by hidden assumptions.
* Nothing in this file is an empirical claim about any organism. Biology enters through
  models and hypotheses declared by the user.
-/

namespace BioLib

/-- Identifier of an entity, claim, model or context in the BioLib evidence base. -/
abbrev EntityId := String

/-- A molecular species: protein, metabolite, nucleic acid, lipid, ... -/
structure Molecule where
  id : EntityId
  deriving DecidableEq, Repr

/-- Position of a compartment in the biological hierarchy. -/
inductive CompartmentLevel
  | organelle
  | cell
  | tissue
  | organ
  | organism
  | extracellular
  deriving DecidableEq, Repr

/-- A compartment in which molecules are localised. -/
structure Compartment where
  id : EntityId
  level : CompartmentLevel
  deriving DecidableEq, Repr

/-- A species, e.g. *Mus musculus* or *Homo sapiens*. -/
structure Species where
  id : EntityId
  deriving DecidableEq, Repr

/-- A tissue. -/
structure Tissue where
  id : EntityId
  deriving DecidableEq, Repr

/-- A cell type. -/
structure CellType where
  id : EntityId
  deriving DecidableEq, Repr

/-- A cell state, e.g. exhausted, activated, resting. -/
structure CellState where
  id : EntityId
  deriving DecidableEq, Repr

/-- A reaction, identified by name. Its stoichiometry is kept in a separate structure so
    that mass-balance statements can be phrased as statements about finite sums. -/
structure Reaction where
  id : EntityId
  deriving DecidableEq, Repr

/-- Amount of a molecule in a compartment.

Nonnegativity is part of the type: an `Amount` is a real number together with the proof
that it is nonnegative, because that is what the physical meaning of an amount requires. -/
structure Amount where
  /-- The numerical value, in the model's amount unit. -/
  val : ℝ
  /-- Amounts cannot be negative. -/
  nonneg : 0 ≤ val

instance : Add Amount := ⟨fun a b => ⟨a.val + b.val, add_nonneg a.nonneg b.nonneg⟩⟩
instance : Zero Amount := ⟨⟨0, le_refl 0⟩⟩
instance : Coe Amount ℝ := ⟨Amount.val⟩

@[simp] theorem Amount.add_val (a b : Amount) : (a + b).val = a.val + b.val := rfl

@[simp] theorem Amount.zero_val : (0 : Amount).val = 0 := rfl

/-- Amounts are nonnegative, by construction. -/
theorem Amount.val_nonneg (a : Amount) : 0 ≤ a.val := a.nonneg

/-- Concentration: amount per unit volume, in the model's concentration unit. -/
abbrev Concentration := ℝ

/-- Signed flux through a reaction or a transport step. -/
abbrev Flux := ℝ

/-- Time, measured from the start of the experiment, in the model's time unit. -/
abbrev Time := ℝ

/-- The kinds of perturbation BioLib can talk about. -/
inductive InterventionKind
  | knockout
  | knockdown
  | inhibit
  | activate
  | dose
  | clamp
  | deplete
  | supplement
  deriving DecidableEq, Repr

/-- An intervention applied to a biological entity. -/
structure Intervention where
  target : EntityId
  kind : InterventionKind
  magnitude : Option ℝ := none

/-- A measured readout of an entity at a time. -/
structure Observation where
  subject : EntityId
  value : ℝ
  time : Time

/-- The experimental context a claim is asserted in.

Knowledge recorded in one context is not transferable to another without an explicit
bridge assumption, so the context is part of the data, not a comment on it. -/
structure BiologicalContext where
  species : Species
  tissue : Option Tissue := none
  cellType : Option CellType := none
  cellState : Option CellState := none
  compartment : Option Compartment := none
  timeWindow : Option (Time × Time) := none

/-- A biological model: a context together with a response function that gives the value
    of every entity at every time under every intervention. -/
structure BiologicalModel where
  id : EntityId
  context : BiologicalContext
  response : Intervention → Time → EntityId → ℝ

/-- The baseline regime: no perturbation is applied.

Defined once, outside the model, so that "the same baseline" is literally the same term
when two models are compared. -/
def baselineIntervention : Intervention :=
  { target := "", kind := .dose, magnitude := none }

/-- Effect of an intervention on an entity at a time, relative to baseline. -/
def BiologicalModel.effect (M : BiologicalModel) (i : Intervention) (e : EntityId) (t : Time) : ℝ :=
  M.response i t e - M.response baselineIntervention t e

/-- An explicit bridge between two models in different contexts: a map of entities that
    is asserted to preserve the response of the model.

This is the only way a conclusion may cross a context boundary, and it is a *hypothesis
supplied by the user*, not something BioLib can infer. -/
structure ContextBridge (M₁ M₂ : BiologicalModel) where
  /-- How entities of the source context are identified with entities of the target. -/
  map : EntityId → EntityId
  /-- The bridge asserts that responses agree under this identification. -/
  preserves : ∀ (i : Intervention) (t : Time) (e : EntityId),
    M₂.response i t (map e) = M₁.response i t e

/-- Context transfer under an explicit equivalence: an intervention effect computed in
    the source context equals the effect computed in the target context, for entities
    that the bridge identifies. -/
theorem effect_transfer {M₁ M₂ : BiologicalModel} (B : ContextBridge M₁ M₂)
    (i : Intervention) (e : EntityId) (t : Time) :
    M₂.effect i (B.map e) t = M₁.effect i e t := by
  simp only [BiologicalModel.effect, B.preserves i t e, B.preserves baselineIntervention t e]

end BioLib
