
import base64
import cv2
import io
from pathlib import Path
from PIL import Image
from data_loader import DataLoader, DATASET


class CreativeAnalyzer:

    def __init__(self, dataset_path=DATASET):
        self.dataset = Path(dataset_path).resolve()

    def get_media_path(self, media_path):
        if not media_path:
            return None

        path = (self.dataset / media_path).resolve()

        if not path.is_relative_to(self.dataset):
            return None

        return path if path.is_file() else None

    def encode_image(self, image):
        image = image.convert("RGB")
        image.thumbnail((768, 768))

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=85)

        encoded = base64.b64encode(
            buffer.getvalue()
        ).decode("utf-8")

        return "data:image/jpeg;base64," + encoded

    def inspect_image(self, path):
        with Image.open(path) as image:
            return {
                "media_type": "image",
                "width": image.width,
                "height": image.height,
                "image_url": self.encode_image(image)
            }

    def inspect_video(self, path, segments=None):
        capture = cv2.VideoCapture(str(path))

        if not capture.isOpened():
            capture.release()
            return {
                "media_type": "video",
                "error": "Unable to open video"
            }

        try:
            fps = capture.get(cv2.CAP_PROP_FPS)
            frame_count = capture.get(
                cv2.CAP_PROP_FRAME_COUNT
            )

            duration = frame_count / fps if fps > 0 else 0

            timestamps = {
                0.0,
                duration * 0.25,
                duration * 0.50,
                duration * 0.75,
                max(0, duration - 0.25)
            }

            for segment in segments or []:
                start = segment["segment_start_ms"] / 1000
                end = segment["segment_end_ms"] / 1000

                timestamps.add(start)
                timestamps.add((start + end) / 2)

            timestamps = sorted(
                t for t in timestamps
                if 0 <= t < duration
            )

            frames = []

            for timestamp in timestamps:
                capture.set(
                    cv2.CAP_PROP_POS_MSEC,
                    timestamp * 1000
                )

                success, frame = capture.read()

                if not success:
                    continue

                frame = cv2.cvtColor(
                    frame, cv2.COLOR_BGR2RGB
                )

                image = Image.fromarray(frame)

                frames.append({
                    "timestamp_seconds": round(timestamp, 2),
                    "image_url": self.encode_image(image)
                })

            return {
                "media_type": "video",
                "duration_seconds": round(duration, 2),
                "frames": frames
            }

        finally:
            capture.release()

    def analyze_segments(self, segments):
        results = []

        for segment in segments:
            starts = segment["playbacks_at_start"]
            ends = segment["playbacks_at_end"]
            clicks = segment["cta_clicks"]

            retention = (
                round(ends / starts * 100, 2)
                if starts and ends is not None
                else None
            )

            click_rate = (
                round(clicks / starts * 100, 2)
                if starts and clicks is not None
                else None
            )

            results.append({
                "source_id": segment["segment_report_id"],
                "delivery_id": segment["delivery_id"],
                "start_seconds": (
                    segment["segment_start_ms"] / 1000
                ),
                "end_seconds": (
                    segment["segment_end_ms"] / 1000
                ),
                "playbacks_at_start": starts,
                "playbacks_at_end": ends,
                "cta_clicks": clicks,
                "retention_pct": retention,
                "cta_clicks_per_100_playbacks": click_rate
            })

        return results

    def inspect_ad(self, ad, segments=None):
        result = {
            "ad_id": ad["ad_id"],
            "brand": ad.get("brand"),
            "ad_source": ad.get("ad_source"),
            "ad_copy": ad.get("ad_copy"),
            "cta": ad.get("cta"),
            "media_path": ad.get("media_path"),
            "segment_metrics": self.analyze_segments(
                segments or []
            )
        }

        path = self.get_media_path(ad.get("media_path"))

        if path is None:
            result["media_type"] = (
                "text_only" if not ad.get("media_path")
                else "unavailable"
            )
            return result

        extension = path.suffix.lower()

        try:
            if extension in {
                ".jpg", ".jpeg", ".png",
                ".webp", ".bmp", ".gif"
            }:
                result.update(self.inspect_image(path))

            elif extension in {
                ".mp4", ".mov", ".avi",
                ".mkv", ".webm"
            }:
                result.update(
                    self.inspect_video(path, segments)
                )

            else:
                result["media_type"] = "unsupported"

        except Exception as error:
            result["media_type"] = "unavailable"
            result["error"] = str(error)

        return result

    def analyze_case(self, data, selected_ad_ids=None):
        delivery_to_ad = {
            row["delivery_id"]: row["ad_id"]
            for row in data["deliveries"]
        }

        results = []

        for ad in data["ads"]:
            ad_id = ad["ad_id"]

            if selected_ad_ids is not None:
                if ad_id not in selected_ad_ids:
                    continue

            segments = [
                segment
                for segment in data["video_segments"]
                if delivery_to_ad.get(
                    segment["delivery_id"]
                ) == ad_id
            ]

            results.append(
                self.inspect_ad(ad, segments)
            )

        return results


if __name__ == "__main__":
    loader = DataLoader()
    analyzer = CreativeAnalyzer()

    request = loader.load_requests(sample=True)[0]
    data = loader.get_case_data(request)

    selected_ads = {
        row["ad_id"]
        for row in data["deliveries"]
    }

    results = analyzer.analyze_case(
        data, selected_ads
    )

    print("Case:", request["case_id"])

    for result in results:
        print("\nAd:", result["ad_id"])
        print("Brand:", result["brand"])
        print("Copy:", result["ad_copy"])
        print("CTA:", result["cta"])
        print("Media type:", result["media_type"])

        if result.get("error"):
            print("Error:", result["error"])

        if result["media_type"] == "video":
            print(
                "Duration:",
                result.get("duration_seconds")
            )
            print(
                "Extracted frames:",
                len(result.get("frames", []))
            )

        for segment in result["segment_metrics"]:
            print(
                "Segment:",
                segment["start_seconds"],
                "-",
                segment["end_seconds"],
                "CTA clicks per 100 playbacks:",
                segment["cta_clicks_per_100_playbacks"]
            )

    print("\nCREATIVE ANALYZER SUCCESSFUL")
