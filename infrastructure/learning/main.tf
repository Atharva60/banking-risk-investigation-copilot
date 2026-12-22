# Allow EC2 servers to assume this role.
resource "aws_iam_role" "server" {
  name                 = "${var.name}-server"
  permissions_boundary = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:policy/banking-risk-learning-boundary"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

# Let the server communicate with AWS Systems Manager.
resource "aws_iam_role_policy_attachment" "session_manager" {
  role       = aws_iam_role.server.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# EC2 uses an instance profile to receive its IAM role.
resource "aws_iam_instance_profile" "server" {
  name = "${var.name}-server"
  role = aws_iam_role.server.name
}

# Block incoming connections; allow outbound connections.
resource "aws_security_group" "server" {
  name_prefix = "${var.name}-"
  description = "Learning server: outbound access, no inbound access"
  vpc_id      = var.vpc_id

  egress {
    description = "Outbound connectivity for AWS, Gemini and downloads"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
