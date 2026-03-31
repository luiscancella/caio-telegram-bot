

class ScheduledVideo:
    """A class to represent a scheduled video."""
    
    def __init__(
            self,
            video_path: str,
            scheduled_time: str
            ):
        self.video_path = video_path
        self.scheduled_time = scheduled_time