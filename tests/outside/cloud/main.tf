# Planted problem for the test suite: SSH is open to the whole internet.
# Nothing here is ever deployed. Do not copy it.

resource "aws_security_group" "planted" {
  name        = "planted"
  description = "Planted problem for the Argus test suite"

  ingress {
    description = "SSH from anywhere"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
