"""Position evaluation for the Normal Monster milestone."""

from .observation import Monster, Observation


def attack_power(board: tuple[Monster, ...]) -> int:
    return sum(monster.card.attack for monster in board if monster.card and monster.in_attack and not monster.cannot_attack)


def strongest_attack(board: tuple[Monster, ...]) -> int:
    return max((monster.card.attack for monster in board
                if monster.card and monster.in_attack and not monster.cannot_attack), default=0)


def board_value(board: tuple[Monster, ...]) -> float:
    total = 0.0
    for monster in board:
        if monster.card is None:
            total += 1.6
        else:
            relevant_stat = monster.card.attack if monster.in_attack else monster.card.defense
            total += 1 + relevant_stat / 1100
    return total


def evaluate_position(view: Observation) -> float:
    control = board_value(view.own) - board_value(view.opposing)
    resources = 0.3 * (len(view.hand) - view.opposing_hand_count)
    life = (view.life - view.opposing_life) / 8000
    open_pressure = (attack_power(view.own) / 2500 if not view.opposing else 0)
    open_threat = (attack_power(view.opposing) / 2500 if not view.own else 0)
    return control + resources + life + open_pressure - open_threat


def is_winning(view: Observation) -> bool:
    immediate_threat = not view.own and attack_power(view.opposing) >= view.life
    return not immediate_threat and evaluate_position(view) >= 1.5
