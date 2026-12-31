import asyncio
import os
import sys

# Add current directory to path
sys.path.append(os.getcwd())

from app.integrations.lms.canvas import CanvasService

async def debug_grades():
    print("--- Debugging Canvas Grades Logic ---")
    
    # Hardcoded credentials as in api.py
    token = os.environ["CANVAS_API_TOKEN"]
    base_url = "https://canvas.instructure.com/api/v1"
    
    service = CanvasService(base_url=base_url, access_token=token)
    
    try:
        print("Calling get_course_grades()...")
        grades = await service.get_course_grades()
        print("Success!")
        print(grades)
    except Exception as e:
        print(f"FAILED: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_grades())
