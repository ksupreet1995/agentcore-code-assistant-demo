"""Pre-built demo scenarios to showcase agent capabilities."""

SCENARIOS = {
    "1_structure": {
        "name": "Codebase Structure",
        "prompt": "What's the project structure? List the main modules and describe what each one does.",
        "shows": "Agent navigates the cloned repo using Code Interpreter",
    },
    "2_auth_middleware": {
        "name": "Find Auth Middleware",
        "prompt": "Find all authentication and authorization middleware. What patterns are used? Are there any security issues?",
        "shows": "Agent greps + reads files + analyzes security patterns",
    },
    "3_api_data": {
        "name": "Get Live API Data",
        "prompt": "Get the list of active users from the API. What roles do they have?",
        "shows": "Agent calls Gateway (listUsers operation)",
    },
    "4_cross_reference": {
        "name": "Cross-Reference Code + API",
        "prompt": "Get all users from the API, then check the auth middleware code — does it properly enforce admin-only access on the user listing endpoint?",
        "shows": "Agent uses BOTH tools: Gateway for live data + Code Interpreter for code reading",
    },
    "5_bug_hunt": {
        "name": "Find Bugs",
        "prompt": "Search the codebase for common bugs: silent exception handling, missing error logging, potential security issues. Give me a prioritized list.",
        "shows": "Agent systematically greps and analyzes code for patterns",
    },
    "6_payment_flow": {
        "name": "Trace Payment Flow",
        "prompt": "Trace the payment processing flow end-to-end. Start from order creation through to payment webhooks. Are there any issues with the webhook signature verification?",
        "shows": "Agent reads multiple files and traces logic across modules",
    },
    "7_api_code_match": {
        "name": "Verify API Matches Code",
        "prompt": "Check payment pay_001 status via the API, then read the payment processor code. Does the code support all the statuses that might come back from the API?",
        "shows": "Agent calls getPaymentStatus via Gateway + reads processor.py",
    },
}


if __name__ == "__main__":
    print("Available Demo Scenarios:")
    print("=" * 60)
    for key, scenario in SCENARIOS.items():
        print(f"\n  {key}: {scenario['name']}")
        print(f"    Prompt: {scenario['prompt'][:80]}...")
        print(f"    Shows:  {scenario['shows']}")
    print(f"\n{'='*60}")
    print("\nUsage: python demo/run_demo.py '<prompt from above>'")
