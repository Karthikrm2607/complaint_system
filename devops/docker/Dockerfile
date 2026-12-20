# AWS Glue 4.0 local development image; production execution uses managed Glue jobs.
FROM public.ecr.aws/glue/aws-glue-libs:glue_libs_4.0.0_image_01

# Keep project scripts and local inputs under a predictable working directory.
WORKDIR /app

# Package source code, delta fixtures, and the JDBC dependency for container runs.
COPY glue_scripts/ /app/glue_scripts/
COPY __data/ /app/data/
COPY devops/jars/ /app/jars/

# Make repository Glue modules importable by local Spark commands.
ENV PYTHONPATH=/app/glue_scripts

# Default to a harmless readiness message; callers override this command to run a job.
CMD ["python", "-c", "print('AWS Glue local runtime is ready. Override the command to run a Glue script.')"]
