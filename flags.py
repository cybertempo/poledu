"""Everything that talks to Flagsmith lives here.

Flags used by the app:
  anonymous_posting  multivariate, the A/B test. 'control' = posts show your name,
                     'anonymous' = a "Post anonymously" option is offered.
  wiki_links         on/off release flag and kill switch for [[Lesson title]] links.
  notes_sidebar      on/off release flag for the personal notes sidebar.
  anonymity_mode     remote config: what the 'anonymous' group gets.
                     'anonymous' = posts show "Anonymous", no name stored;
                     'username'  = Reddit-style: an anonymous username (u/name)
                                   shown on every post, so people are
                                   recognisable without revealing who they are.

Events sent (names must match the metrics in Flagsmith exactly, case included):
  question_posted    a visitor asked a question (main metric, should go up)
  post_reported      a visitor's post was reported (guardrail, should go down)
"""
import atexit
import json
import os
import pathlib

from flagsmith import EventProcessorConfig, Flagsmith
from flagsmith.models import DefaultFlag

EXPERIMENT_FLAG = "anonymous_posting"
WIKI_FLAG = "wiki_links"
NOTES_FLAG = "notes_sidebar"
ANON_MODE_FLAG = "anonymity_mode"
ANON_MODES = ("anonymous", "username")
EVENT_QUESTION = "question_posted"
EVENT_REPORTED = "post_reported"

ROOT = pathlib.Path(__file__).resolve().parent

# Safe fallbacks if Flagsmith can't be reached: everyone gets the control
# experience and the newest feature is off. The app keeps working either way.
_DEFAULTS = {
    EXPERIMENT_FLAG: DefaultFlag(enabled=True, value="control"),
    WIKI_FLAG: DefaultFlag(enabled=False, value=None),
    ANON_MODE_FLAG: DefaultFlag(enabled=True, value="anonymous"),
}


def _default_flag(feature_name: str) -> DefaultFlag:
    return _DEFAULTS.get(feature_name, DefaultFlag(enabled=False, value=None))


def _environment_key() -> str:
    """FLAGSMITH_ENVIRONMENT_KEY wins; otherwise the key `flagsmith init` wrote."""
    key = os.environ.get("FLAGSMITH_ENVIRONMENT_KEY")
    if key:
        return key
    return json.loads((ROOT / "flagsmith.json").read_text())["environment"]


client = Flagsmith(
    environment_key=_environment_key(),
    enable_events=True,
    event_processor_config=EventProcessorConfig(),
    default_flag_handler=_default_flag,
    request_timeout_seconds=3,
)

# The SDK buffers events and sends them every few seconds. It does not flush on
# its own at exit, so send whatever is left when the server stops.
atexit.register(client.close)


class VisitorFlags:
    """The flags one visitor sees, fetched with a single API call."""

    def __init__(self, visitor_id: str):
        self.visitor_id = visitor_id
        self._flags = client.get_identity_flags(visitor_id)
        self._experiment_flag = self._flags.get_flag(EXPERIMENT_FLAG)

    @property
    def variant(self) -> str:
        flag = self._experiment_flag
        return flag.value if flag.enabled and flag.value else "control"

    @property
    def anonymous_allowed(self) -> bool:
        return self.variant == "anonymous"

    @property
    def wiki_links(self) -> bool:
        return self._flags.is_feature_enabled(WIKI_FLAG)

    @property
    def notes(self) -> bool:
        return self._flags.is_feature_enabled(NOTES_FLAG)

    @property
    def anonymity_mode(self) -> str:
        """'anonymous' or 'username'. Only matters for the 'anonymous' group."""
        flag = self._flags.get_flag(ANON_MODE_FLAG)
        value = flag.value if flag.enabled else None
        return value if value in ANON_MODES else "anonymous"

    def record_exposure(self) -> None:
        """Call where the visitor actually SEES the variation: any page with a
        "Start a discussion" button or a post form.

        Same checks as the SDK's get_experiment_flag(): only an enabled flag,
        for a visitor enrolled in a running experiment, with a variant key.
        Flagsmith de-duplicates exposures, so calling this on every view is fine.
        """
        flag = self._experiment_flag
        experiment = getattr(flag, "experiment", None)
        variant_key = getattr(flag, "variant", None)
        if flag.enabled and experiment and experiment.in_experiment and variant_key:
            client.track_exposure_event(
                feature_name=EXPERIMENT_FLAG,
                identifier=self.visitor_id,
                value=variant_key,
                metadata={"experiment_id": experiment.id},
            )


def track_question(visitor_id: str, posted_as: str = "name") -> None:
    # posted_as: 'name', 'anonymous' or 'username'. Sent as metadata so the
    # warehouse can also show HOW people chose to post, not only whether they did.
    client.track_event(EVENT_QUESTION, identifier=visitor_id, metadata={"posted_as": posted_as})


def track_reported(author_visitor_id: str) -> None:
    # Sent under the AUTHOR's identity: the guardrail asks "do anonymous
    # posters get reported more?", so the event belongs to whoever wrote it.
    client.track_event(EVENT_REPORTED, identifier=author_visitor_id)
