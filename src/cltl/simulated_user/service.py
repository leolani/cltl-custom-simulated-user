import logging
from collections import defaultdict, deque
from cltl.combot.event.emissor import TextSignalEvent
from cltl.combot.infra.config import ConfigurationManager
from cltl.combot.infra.event import Event, EventBus
from cltl.combot.infra.resource import ResourceManager
from cltl.combot.infra.time_util import timestamp_now
from cltl.combot.infra.topic_worker import TopicWorker
from cltl.combot.infra.event.util import extract_scenario_id
from emissor.representation.scenario import TextSignal
from cltl.simulated_user.api import SimulatedUser

logger = logging.getLogger(__name__)

NR_OF_HISTORY_TURNS = 12

class SimulatedUserService:
    """
    Service used to integrate the component into applications.
    """
    @classmethod
    def from_config(cls, simulated_user: SimulatedUser, event_bus: EventBus, resource_manager: ResourceManager,
                    config_manager: ConfigurationManager):
        config = config_manager.get_config("cltl.simulated_user")
        max_turns = config.get_int("max_turns") if "max_turns" in config and config.get("max_turns") else 0
        image_topic = config.get("topic_object") if "topic_object" in config else ""
        input_topic = config.get("topic_in")
        output_topic = config.get("topic_out")
        return cls(input_topic, output_topic, image_topic, simulated_user,
                   event_bus, resource_manager, max_turns)

    def __init__(self, input_topic: str, output_topic: str, image_topic: str, simulated_user: SimulatedUser,
                 event_bus: EventBus, resource_manager: ResourceManager, max_turns: int = 0):
        self._simulated_user = simulated_user
        self._event_bus = event_bus
        self._resource_manager = resource_manager
        self._input_topic = input_topic
        self._output_topic = output_topic
        self._image_topic = image_topic
        self._observations = {}
        self._history = defaultdict(lambda: deque(maxlen=NR_OF_HISTORY_TURNS))
        self._topic_worker = None
        self._max_turns = max_turns
        self._turns = {}

    def start(self, timeout=30):
        topics = [self._input_topic] + ([self._image_topic] if self._image_topic else [])
        self._topic_worker = TopicWorker(topics, self._event_bus, provides=[self._output_topic],
                                         resource_manager=self._resource_manager, processor=self._process,  buffer_size=64,
                                         name=self.__class__.__name__)
        self._topic_worker.start().wait()

    def stop(self):
        if not self._topic_worker:
            return

        self._topic_worker.stop()
        self._topic_worker.await_stop()
        self._topic_worker = None

    # def _process(self, event: Event[TextSignalEvent]):
    #     scenario_id = extract_scenario_id(event)
    #     # Stop the simulated-users responds if it had reached its maximum number of turns for this scenario
    #     if self._max_turns and self._turns.get(scenario_id, 0) >= self._max_turns:
    #         logger.warning(f"The user reached max_turns ({self._max_turns}) per scenario (id{scenario_id}), not answering")
    #         return
    #     else:
    #         self._turns[scenario_id] = self._turns.get(scenario_id, 0) + 1
    #
    #     response = self._simulated_user.respond(event.payload.signal.text)
    #     if not response:
    #         logger.warning(f"Response generation failed for scenario (id{scenario_id})")
    #         return
    #
    #     signal = TextSignal.for_scenario(scenario_id, timestamp_now(), timestamp_now(), None, response)
    #     self._event_bus.publish(self._output_topic,
    #                             Event.for_scenario_payload(scenario_id, TextSignalEvent.for_speaker(signal),
    #                                                        source=event))


    def _process(self, event: Event):
        if self._image_topic and event.metadata.topic == self._image_topic:
            self._process_object(event)
        elif event.metadata.topic == self._input_topic:
            self._process_text(event)
        else:
            logger.warning("Ignoring event on unexpected topic %s", event.metadata.topic)

    def _process_text(self, event: Event[TextSignalEvent]):
        text = event.payload.signal.text
        if not text or not text.strip():
            return

        scenario_id = extract_scenario_id(event)


        if self._observations[scenario_id] >= 2:
            # Stop the simulated-users responds if it had reached its maximum number of turns for this scenario
            if self._max_turns and self._turns.get(scenario_id, 0) >= self._max_turns:
                logger.warning(f"The user reached max_turns ({self._max_turns}) per scenario (id{scenario_id}), no longer responding")
                response = "Goodbye"
            else:
                self._turns[scenario_id] = self._turns.get(scenario_id, 0) + 1
                response = self._simulated_user.respond(text)
            if not response:
                return
            self._event_bus.publish(self._output_topic,
                                    Event.for_scenario_payload(scenario_id, self._create_payload(response, scenario_id),
                                                               source=event))
        else:
            logger.warning("Not enough observations yet for scenario %s, %s", scenario_id, self._observations[scenario_id])

    def _process_object(self, event: Event):
        scenario_id = extract_scenario_id(event)
        if scenario_id not in self._observations:
            self._observations[scenario_id] = 1
        else:
            self._observations[scenario_id] +=1
        logger.info("New image detected for scenario %s: %s", scenario_id, self._observations[scenario_id])
        if self._observations[scenario_id] == 2:
            response = self._simulated_user.respond_to_history()
            if not response:
                return
            self._event_bus.publish(self._output_topic,
                                    Event.for_scenario_payload(scenario_id, self._create_payload(response, scenario_id),
                                                               source=event))

    def _create_payload(self, response, scenario_id):
        signal = TextSignal.for_scenario(scenario_id, timestamp_now(), timestamp_now(), None, response)
        # for_agent, not for_speaker: annotates the signal as coming from the
        # agent, which is what puts the reply on the agent's side of the chat.
        return TextSignalEvent.for_speaker(signal)
