% Facts
starting_position(1).
last_5_race_avg(5).



% Rules
podium(loss) :-
    starting_position(S),
    last_5_race_avg(A),
    S > 4.5,
    A > 4.5.

podium(win) :-
    starting_position(S),
    S < 1.5.

% Query wrapper
decision(X) :- podium(X).