%Knowlege Base Model of Charles Leclerc Podium Prediction
%Facts
starting_position(1).
last_5_race_avg(5).
cricket_podium_history(5).
ferrari_las_5_pod(3).
round(3).



%Rules
podium(yes) :-     starting_position(Start_pos), Start_pos =< 1.5.

podium(no) :-     starting_position(Start_pos), last_5_race_avg(Last_5_avg), Start_pos > 4.5, Last_5_avg > 4.5.
podium(yes) :-     starting_position(Start_pos), last_5_race_avg(Last_5_avg), Start_pos > 4.5, Last_5_avg =< 4.5.

podium(yes) :-     starting_position(Start_pos), Start_pos =< 4.5, Start_pos > 1.5, cricket_podium_history(Cri_pod_his), ferrari_las_5_pod(Last_5_pod), Cri_pod_his > 0.5, Last_5_pod =< 2.5.
podium(yes) :-     starting_position(Start_pos), Start_pos =< 4.5, Start_pos > 1.5, cricket_podium_history(Cri_pod_his), ferrari_las_5_pod(Last_5_pod), round(Roun), Cri_pod_his > 0.5, Last_5_pod > 2.5, Roun > 9.

podium(no) :-     starting_position(Start_pos), Start_pos =< 4.5, Start_pos > 1.5, cricket_podium_history(Cri_pod_his), ferrari_las_5_pod(Last_5_pod), round(Roun), Cri_pod_his > 0.5, Last_5_pod > 2.5, Roun =< 9.

podium(no) :-     starting_position(Start_pos), Start_pos =< 4.5, Start_pos > 3.5, cricket_podium_history(Cri_pod_his), Cri_pod_his =< 0.5.
podium(yes) :-     starting_position(Start_pos), Start_pos =< 3.5, Start_pos > 1.5, cricket_podium_history(Cri_pod_his), Cri_pod_his =< 0.5.

%query: podium(X).