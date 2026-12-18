import BioLib.Foundations.Basic
import BioLib.Foundations.Sum
import BioLib.Causality.Basic
import BioLib.Causality.Models
import BioLib.Conservation.Basic
import BioLib.Metabolism.Basic
import BioLib.Dynamics.Basic
import BioLib.Transport.Basic
import BioLib.Identifiability.Basic
import BioLib.PhaseIII.Basic

/-!
# BioLib

A formal foundation for biological discovery.

Every theorem in this library is machine-checked, and every theorem states the assumptions
it needs. A proof says that a conclusion follows from a stated model; it does not say that
the model is true of any particular cell, tissue or patient. That gap is what the evidence
layer is for.
-/
