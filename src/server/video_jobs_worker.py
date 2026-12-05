from server.video_jobs import generate_video
import sys

if __name__ == "__main__":
    job_id = sys.argv[1]
    book_id = int(sys.argv[2])
    generate_video(job_id, book_id)
