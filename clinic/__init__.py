"""ClinVault: a private, auditable clinical data platform."""


class PipelineError(Exception):
    """A failure whose message is safe to show: it never contains source values."""
