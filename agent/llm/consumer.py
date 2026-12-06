"""Provider ownership shared by direct consumers and coordinated workers."""
from functools import wraps
import logging


def owned_operation(operation):
    @wraps(operation)
    async def wrapped(self, *args, **kwargs):
        try:
            return await operation(self, *args, **kwargs)
        finally:
            await self.close()
    return wrapped


class ProviderConsumer:
    async def close(self):
        if self._owns_provider:
            try:
                await self._provider.close()
            except Exception:
                # Cleanup must never leak provider details or mask accepted evidence.
                logging.getLogger(__name__).warning('Provider cleanup failed')

    def _set_provider(self, provider, output_language, factory):
        if output_language not in ('es', 'en'):
            raise ValueError('Unsupported output language')
        self.output_language = output_language
        self._owns_provider = provider is None
        self._provider = provider if provider is not None else factory(self.config.provider, self.config)
