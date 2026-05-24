"""main.py — Entry point for the golf game."""

from golf import Game, Player, ScoreManager, make_default_course


def main():
    name = input("Enter your name: ").strip()
    if not name:
        name = "Player"

    player  = Player(name)
    course  = make_default_course()
    sm      = ScoreManager("scores.json")
    game    = Game(player, course, sm)
    game.run()


if __name__ == "__main__":
    main()
