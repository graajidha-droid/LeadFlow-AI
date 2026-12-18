# Reflection

While working on LeadFlow AI, I learned how an AI-powered workflow can automate lead qualification while keeping important business decisions under controlled rules. I chose to use Gemini for understanding customer enquiries and Python for scoring and routing. This separation makes the workflow more predictable, explainable and resistant to manipulation.

I used SQLite to keep the application simple and easy to run locally. Although Supabase would be suitable for a larger application, SQLite was sufficient for demonstrating CRM storage, duplicate handling and conversation history within the assignment scope.

One challenge during evaluation was the initial Gemini model exceeding its timeout. Switching to Gemini 3.1 Flash-Lite allowed the live evaluation to complete successfully.

The most interesting result was the difference between the two prompt versions. Both achieved 100% Hot-lead recall, but Prompt V2 improved routing correctness from 70% to 97.5% and classification accuracy from 91.30% to 95.65%. This helped me understand that identifying a lead correctly and taking the correct action are two different aspects of workflow quality.

Prompt V2 achieved an average processing time of 1.28 seconds, with an estimated cost of $0.000252 per lead. However, the dataset contains only 40 synthetic scenarios, so these results should not be considered representative of all real-world enquiries.

The current application uses simulated messaging and consultation booking. Cross-channel duplicate detection also depends on customers providing reliable shared contact information. With additional development time, I would prioritize real calendar integration, a larger independently labelled dataset and stronger reliability mechanisms before enabling real customer outreach.

I used OpenAI Codex to assist with implementation, debugging, testing and documentation. Reviewing the workflow and manually testing customer enquiries helped me better understand agentic AI workflows, prompt engineering, structured outputs, guardrails and evaluation metrics.