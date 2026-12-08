# fundz-ai
Fundz AI — AI-powered personal finance platform


## CSV to JSON Agent

This is an AI agent that watches a folder for new CSV files and automatically converts them to formatted JSON.

### How it works
1. Put CSV files in input_csv folder
2. Agent checks every 2 seconds for new files
3. It reads headers, keeps special characters correct
4. It creates pretty JSON in output_json folder
5. It logs every conversion in conversion.log

### How to run
python csv_to_json_agent.py
