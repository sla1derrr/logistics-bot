"""Handler registration for Logistic Assistant."""

from aiogram import Dispatcher

from bot.handlers import cargo, common, history, rates, reference, route


def register_all_handlers(dp: Dispatcher) -> None:
    dp.include_router(common.router)
    dp.include_router(route.router)
    dp.include_router(cargo.router)
    dp.include_router(rates.router)
    dp.include_router(reference.router)
    dp.include_router(history.router)
