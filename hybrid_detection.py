import cv2

face_model = cv2.FaceDetectorYN.create(
    "face_detection_yunet.onnx", "", (640, 480), 0.6
)

def hybrid_count(frame, person_boxes):
    h, w = frame.shape[:2]
    face_model.setInputSize((w, h))
    _, faces = face_model.detect(frame)

    if faces is None:
        return len(person_boxes), []

    candidates = []

    for fi, face in enumerate(faces):
        x, y, bw, bh = face[:4]
        cx = x + bw / 2
        cy = y + bh / 2

        for pi, box in enumerate(person_boxes):
            x1, y1, x2, y2 = box

            if x1 <= cx <= x2 and y1 <= cy <= y2:
                px = (x1 + x2) / 2
                py = y1 + (y2 - y1) * 0.15

                distance = (
                    ((cx - px) / max(x2 - x1, 1)) ** 2
                    + ((cy - py) / max(y2 - y1, 1)) ** 2
                )

                candidates.append((distance, fi, pi))

    candidates.sort()

    matched_faces = set()
    matched_persons = set()

    for distance, fi, pi in candidates:
        if fi not in matched_faces and pi not in matched_persons:
            matched_faces.add(fi)
            matched_persons.add(pi)

    extra_faces = []

    for fi, face in enumerate(faces):
        if fi not in matched_faces:
            x, y, bw, bh = face[:4].astype(int)
            extra_faces.append((x, y, bw, bh))

    total = len(person_boxes) + len(extra_faces)

    return total, extra_faces

