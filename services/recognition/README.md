# Recognition service (planned)

The first milestone focuses on the viewer and stable HouseSpec contract. The Python service will be added incrementally.

## Planned API

- `POST /api/recognitions`: upload an image and return a recognition job.
- `GET /api/recognitions/{id}`: status, extracted candidates, confidence and overlay references.
- `POST /api/recognitions/{id}/confirm`: accept user corrections and return validated HouseSpec.

## Recognition pipeline

1. Normalize image orientation and crop the drawing region.
2. Detect wall candidates with OpenCV.
3. Estimate scale from dimension annotations or a user-provided known measurement.
4. Detect openings and room labels as candidates.
5. Produce confidence values and an overlay for human review.

No dimensions or structural classifications should be presented as verified when they are estimated.
