# EventSync (IROS 2025) on the CPU, without MATLAB and without windows.
#
#   docker build -t eventsync:demo .
#   docker run --rm eventsync:demo
#
# The demo (about 5 minutes with 2 CPU cores) checks the results recorded in output/test and
# runs the unchanged src/esim_ssac.py on simulated events. STAND-INS: matlab.engine is a NumPy
# version of estimateFundamentalMatrix (docker/standin), and the events come from
# docker/simulate.py, because the authors' recordings could not be downloaded.
#
#   -e EVENTSYNC_RUNS=1                      fewer trajectories (default 5)
#   -v $PWD/out:/out -e EVENTSYNC_OUT=/out   keep logs, curves and pictures (chmod 777 out)
#
# With the authors' event files, or others in the same format (left.txt, right.txt and, for
# other settings, a test.yaml, all in <data>):
#   docker run --rm -v <data>:/data:ro eventsync:demo
#
# Tests of the patches in docker/patches (they are not applied in the demo):
#   docker run --rm eventsync:demo python /opt/eventsync/test_remarks.py /tmp/remarks
FROM python:3.10-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libgomp1 libx11-6 libglib2.0-0 libusb-1.0-0 patch \
    && rm -rf /var/lib/apt/lists/*

COPY docker/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --retries 10 --timeout 60 --prefer-binary -r /tmp/requirements.txt

# the script and its configuration use this absolute path
COPY LICENSE README.md /home/wlxing/Codes/ssac_github/
COPY config /home/wlxing/Codes/ssac_github/config
COPY src /home/wlxing/Codes/ssac_github/src
COPY output /home/wlxing/Codes/ssac_github/output
COPY docker /opt/eventsync

ENV PYTHONPATH=/opt/eventsync/standin:/opt/eventsync \
    PYTHONDONTWRITEBYTECODE=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    OPENBLAS_NUM_THREADS=2 \
    EVENTSYNC_FAST=1

RUN useradd --create-home demo
USER demo
WORKDIR /home/demo
CMD ["python", "/opt/eventsync/demo.py"]
