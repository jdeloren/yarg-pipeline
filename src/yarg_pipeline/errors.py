"""The one exception this package raises for problems a person can fix."""


class PipelineError(Exception):
    """A step could not finish; the message says why in plain words."""
