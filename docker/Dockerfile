# The web chat, `ag-ui-kit serve`, the gallery, `ag-ui-kit gallery`, with the three
# examples, and the Shop Assistant as an agent to try.
# scripts/build_image.sh prepares the build context: the wheel, requirements.txt with the
# versions of uv.lock, which the tests ran with, and the files of the agent and of the
# examples.
FROM python:3.14-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
COPY requirements.txt *.whl /build/
RUN uv venv /opt/ag-ui-kit \
    && uv pip install --python /opt/ag-ui-kit --no-cache --compile-bytecode \
        --only-binary :all: -r /build/requirements.txt \
    && uv pip install --python /opt/ag-ui-kit --no-cache --compile-bytecode --no-deps \
        /build/*.whl

FROM python:3.14-slim
LABEL org.opencontainers.image.source="https://github.com/jaehyeon-kim/ag-ui-kit"
LABEL org.opencontainers.image.description="A web chat for any AG-UI agent, and a gallery of apps"
LABEL org.opencontainers.image.licenses="MIT"

# tini passes the stop signal on. The image has its packages from uv, so pip is not needed
RUN apt-get update \
    && apt-get install -y --no-install-recommends tini \
    && rm -rf /var/lib/apt/lists/* \
    && pip uninstall --yes --root-user-action=ignore pip \
    && useradd --uid 1000 --create-home chat \
    && install -d -o chat -g chat /data
COPY --from=build /opt/ag-ui-kit /opt/ag-ui-kit
COPY healthcheck.py /opt/healthcheck.py
COPY LICENSES.md /usr/share/doc/ag-ui-kit/LICENSES.md
COPY shop /opt/shop
COPY examples /opt/examples
COPY --chmod=755 shop-assistant /usr/local/bin/shop-assistant

# It listens for other containers and for the port that Docker publishes, so it asks for a
# login: AG_UI_KIT_PASSWORD or AG_UI_KIT_USERS. Only the person who starts the container can
# say AG_UI_KIT_ALLOW_NO_LOGIN, because only they know who reaches the port
ENV PATH=/opt/ag-ui-kit/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    AG_UI_KIT_HOST=0.0.0.0 \
    AG_UI_KIT_PORT=8080 \
    AG_UI_KIT_CONVERSATIONS=/data/conversations.db \
    AG_UI_KIT_GALLERY_DATA=/data/gallery \
    AG_UI_KIT_GALLERY_EXAMPLES=/opt/examples \
    OLLAMA_BASE_URL=http://host.docker.internal:11434/v1
USER chat
WORKDIR /home/chat
# Without VOLUME, because each container of the example agent, which stores nothing, would
# leave an unnamed volume behind. The Compose file gives /data a volume with a name
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --start-interval=1s \
    CMD ["python", "/opt/healthcheck.py"]
ENTRYPOINT ["tini", "--"]
# The agent to try is the same image with the command `shop-assistant`, on port 8000. The
# gallery is the command `ag-ui-kit gallery`, on port 8080
CMD ["ag-ui-kit", "serve"]
