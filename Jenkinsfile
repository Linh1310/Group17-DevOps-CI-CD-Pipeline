pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
    }

    environment {
        IMAGE_NAME = 'group17-vku-task-manager'
        IMAGE_TAG  = "build-${BUILD_NUMBER}"
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Install Dependencies') {
            steps {
                dir('app') {
                    sh 'npm ci'
                }
            }
        }

        stage('Unit Test') {
            steps {
                dir('app') {
                    sh '''
                        mkdir -p coverage
                        node --test --experimental-test-coverage --test-reporter=spec --test-reporter-destination=stdout --test-reporter=lcov --test-reporter-destination=coverage/lcov.info tests/server.test.js
                        sed -i -e "s|^SF:src/|SF:app/src/|" -e "s|^SF:[.]/src/|SF:app/src/|" -e "s|^SF:tests/|SF:app/tests/|" coverage/lcov.info
                    '''
                }
            }
        }

        stage('SonarQube Analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarScanner-CLI'

                    withSonarQubeEnv('SonarQube-Local') {
                        sh """
                            "${scannerHome}/bin/sonar-scanner" \
                            -Dsonar.projectKey=devops-ci-cd \
                            -Dsonar.sources=app/src \
                            -Dsonar.tests=app/tests \
                            -Dsonar.javascript.lcov.reportPaths=app/coverage/lcov.info \
                            -Dsonar.exclusions=**/node_modules/** \
                            -Dsonar.sourceEncoding=UTF-8
                        """
                    }
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 10, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Docker Build') {
            steps {
                 sh 'docker build --pull --no-cache -f docker/Dockerfile.slim -t "${IMAGE_NAME}:${IMAGE_TAG}" .'            
            }
        }

        stage('Trivy Security Gate') {
            steps {
                sh '''
                    sed 's/sudo docker/docker/g' security/scan-image.sh > security/scan-image-ci.sh
                    set +e
                    bash security/scan-image-ci.sh "${IMAGE_NAME}:${IMAGE_TAG}"
                    EXIT_CODE=$?
                    rm -f security/scan-image-ci.sh
                    exit $EXIT_CODE
                '''
            }
        }

        stage('Push to Docker Hub') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'dockerhub-creds',
                    usernameVariable: 'DOCKER_USER',
                    passwordVariable: 'DOCKER_PASS'
                )]) {
                    sh '''
                        echo "$DOCKER_PASS" | docker login -u "$DOCKER_USER" --password-stdin
                        docker tag "${IMAGE_NAME}:${IMAGE_TAG}" "${DOCKER_USER}/${IMAGE_NAME}:${IMAGE_TAG}"
                        docker tag "${IMAGE_NAME}:${IMAGE_TAG}" "${DOCKER_USER}/${IMAGE_NAME}:latest"
                        docker push "${DOCKER_USER}/${IMAGE_NAME}:${IMAGE_TAG}"
                        docker push "${DOCKER_USER}/${IMAGE_NAME}:latest"
                        docker logout
                    '''
                }
            }
        }

        stage('Deploy & Verify') {
            steps {
                sh '''
                    /opt/app/deploy/deploy.sh "${IMAGE_TAG}"
                    curl -fsS http://127.0.0.1/health
                '''
            }
        }
    }

    post {
        always {
            archiveArtifacts artifacts: "security/reports/${env.IMAGE_NAME}_${env.IMAGE_TAG}-*.json",
                             allowEmptyArchive: true
        }
    }
}
