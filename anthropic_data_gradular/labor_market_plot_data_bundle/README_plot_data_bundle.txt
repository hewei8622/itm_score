Labor market plot data bundle

Files:
1) eloundou_2023_occ_level_official_clean.csv
   Official occupation-level exposure data from the OpenAI GPTs-are-GPTs release.
   Key columns:
   - gpt4_E1
   - gpt4_beta_E1_plus_0_5E2
   - gpt4_gamma_E1_plus_E2
   - human_E1
   - human_beta_E1_plus_0_5E2
   - human_gamma_E1_plus_E2

2) eloundou_2023_task_level_official_clean.csv
   Official task-level labels from the OpenAI GPTs-are-GPTs release, plus convenience numeric columns.

3) anthropic_2026_job_exposure_official.csv
   Official occupation-level observed exposure data released with Anthropic's Labor market impacts of AI report.

4) anthropic_radar_plot_reconstruction_check.csv
   Category-level comparison for the attached radar plot.
   - plot_blue_digitized_from_image and plot_red_digitized_from_image are approximate values digitized from the screenshot.
   - anthropic_observed_exposure_weighted is the employment-weighted official red series reconstructed from Anthropic's job_exposure.csv.
   - openai_gpt4_gamma_weighted is the employment-weighted category aggregation from OpenAI official occupation-level data on the same occupation universe.
   This file is meant for checking whether the radar plot is post-processed.

5) anthropic_radar_plot_fit_summary.csv
   RMSE and correlation checks between digitized plot values and official reconstructed series.

Interpretation:
- The GPTs-are-GPTs paper does not directly publish the 22-category radar values shown in the Anthropic figure.
- The attached radar blue series is strongly consistent with an employment-weighted category aggregation of OpenAI's gpt4_gamma (E1 + E2) occupation-level data.
- The attached radar red series is strongly consistent with an employment-weighted category aggregation of Anthropic's official job_exposure.csv.
