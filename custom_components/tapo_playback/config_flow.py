"""Enable the local playback bridge without storing camera credentials."""
from homeassistant import config_entries


class PlaybackFlow(config_entries.ConfigFlow, domain="tapo_playback"):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id("tapo_playback")
        self._abort_if_unique_id_configured()
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Tapo Playback", data={})
