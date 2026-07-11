# Use an official base image
FROM python:3.13.2


# Set the working directory
WORKDIR /opt/bughound

# Install required dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files into the container
COPY . .

# Define entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Start the container with the entrypoint script
ENTRYPOINT ["/entrypoint.sh"]
